import argparse
import sys
from pathlib import Path

from openai import OpenAI
from openai.types.responses import Response
from openai.types.responses.response_input_param import McpApprovalResponse

from auth import create_token_provider

config_dir = str(Path(__file__).resolve().parents[1] / "config")
if config_dir not in sys.path:
    sys.path.insert(0, config_dir)

from apim_mcp_config import TARGET

GREETING = (
    'Chat with obo-apim-hosted-agent. Try "Show my profile" or "List products and prices". '
    "Microsoft sign-in opens after your first message. Type /exit to leave."
)


def show_response(response: Response, *, verbose: bool) -> bool:
    if verbose:
        print(f"Response status: {response.status}")
        print(f"Response ID: {response.id}")
    if response.output_text:
        print(response.output_text if verbose else f"Agent: {response.output_text}")
    consent_required = False
    for item in response.output:
        if item.type == "oauth_consent_request":
            print(f"Toolbox consent required for {item.server_label}. Open this link: {item.consent_link}")
            consent_required = True
    if response.error:
        print(f"Agent error: {response.error.code} ({response.error.message})")
    return consent_required


def get_tool_approval_responses(
    response: Response, *, allow_prompts: bool
) -> list[McpApprovalResponse] | None:
    approvals: list[McpApprovalResponse] = []
    for item in response.output:
        if item.type != "mcp_approval_request":
            continue
        print(f"Tool approval required for {item.name} on {item.server_label}.")
        print(f"Arguments: {item.arguments}")
        if not allow_prompts:
            return None
        print("Type yes to approve this tool call, or press Enter to deny it.")
        approvals.append({
            "type": "mcp_approval_response",
            "approval_request_id": item.id,
            "approve": input().strip().lower() == "yes",
        })
    return approvals


def run_turn(
    client: OpenAI,
    message: str,
    *,
    verbose: bool,
    allow_prompts: bool,
    previous_response_id: str | None = None,
) -> str | None:
    continuation = {"previous_response_id": previous_response_id} if previous_response_id else {}
    response = client.responses.create(input=message, **continuation)
    consent_required = show_response(response, verbose=verbose)
    if consent_required and allow_prompts:
        print("Press Enter after completing Toolbox consent to retry the same request.")
        input()
        response = client.responses.create(input=message, previous_response_id=response.id)
        consent_required = show_response(response, verbose=verbose)

    while not consent_required:
        approvals = get_tool_approval_responses(response, allow_prompts=allow_prompts)
        if approvals is None:
            return None
        if not approvals:
            return response.id if response.status == "completed" else None
        response = client.responses.create(input=approvals, previous_response_id=response.id)
        consent_required = show_response(response, verbose=verbose)
    return None


def run_chat(client: OpenAI) -> int:
    print(GREETING)
    previous_response_id = None
    try:
        while True:
            message = input("\nYou: ").strip()
            if message.lower() in {"exit", "/exit"}:
                break
            if not message:
                continue
            response_id = run_turn(
                client, message, verbose=False, allow_prompts=True, previous_response_id=previous_response_id
            )
            if response_id is not None:
                previous_response_id = response_id
            else:
                print("That request did not complete. You can try again.")
    except (EOFError, KeyboardInterrupt):
        print()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Invoke the OBO hosted agent with Entra delegated authorization")
    parser.add_argument("--auth", choices=["azure-cli", "interactive"], help="Defaults to browser sign-in")
    parser.add_argument("--query", help="Send one message and exit. Omit this to start a chat.")
    args = parser.parse_args()
    if args.query is None and not sys.stdin.isatty():
        parser.error("--query is required when stdin is not a terminal")

    settings = TARGET.client_settings
    endpoint = settings["FOUNDRY_AGENT_ENDPOINT"]
    tenant_id = settings["TENANT_ID"]
    client_id = settings["CLIENT_APP_ID"]
    scope = f"api://{TARGET.blueprint_id}/access_agent"
    auth_mode = args.auth or "interactive"
    credential, token_provider = create_token_provider(auth_mode, tenant_id, client_id or None, scope)

    try:
        with OpenAI(base_url=endpoint, api_key=token_provider, default_query={"api-version": "v1"}) as client:
            if args.query is None:
                return run_chat(client)
            response_id = run_turn(client, args.query, verbose=True, allow_prompts=sys.stdin.isatty())
            return 0 if response_id is not None else 1
    except Exception as exc:
        if "consent" in str(exc).lower() or "authorization" in str(exc).lower():
            print("Authentication or consent required. Complete the Foundry Toolbox consent flow and retry.")
        print(f"Authentication or agent error: {type(exc).__name__}: {exc}")
        return 1
    finally:
        close = getattr(credential, "close", None)
        if close:
            close()


if __name__ == "__main__":
    raise SystemExit(main())
