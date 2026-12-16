import argparse
import json
import time
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen
from uuid import UUID

from azure.identity import AzureCliCredential


ARM = "https://management.azure.com"
API_VERSION = "2025-09-01-preview"
REST_API = "profile-rest"
MCP_API = "profile-mcp"
TOOL = "get_current_user"
SCOPE = "RestProfile.Read"
TOOLS = {
    TOOL: (TOOL, "Read the signed-in user's profile."),
    "listProducts": ("list_products", "Read the sample product catalog."),
}
PRODUCTS_OPERATION = {
    "properties": {
        "displayName": "List products", "method": "GET", "urlTemplate": "/api/products",
        "description": "Returns a sample product catalog as JSON.",
    },
}


def policy(tenant_id: str, api_client_id: str, agent_client_ids: tuple[str, ...]) -> dict:
    applications = "\n".join(f"        <application-id>{client_id}</application-id>" for client_id in agent_client_ids)
    return {"properties": {"format": "rawxml", "value": f"""
<policies>
  <inbound>
    <base />
    <validate-azure-ad-token tenant-id="{tenant_id}" header-name="Authorization" failed-validation-httpcode="401">
      <client-application-ids>
{applications}
      </client-application-ids>
      <audiences>
        <audience>{api_client_id}</audience>
      </audiences>
      <required-claims>
        <claim name="scp" match="any" separator=" ">
          <value>{SCOPE}</value>
        </claim>
      </required-claims>
    </validate-azure-ad-token>
  </inbound>
  <backend><base /></backend>
  <outbound><base /></outbound>
  <on-error><base /></on-error>
</policies>
""".strip()}}


def configure(args) -> str:
    resource = (
        f"/subscriptions/{args.subscription_id}/resourceGroups/{quote(args.resource_group, safe='')}"
        f"/providers/Microsoft.ApiManagement/service/{quote(args.apim_name, safe='')}"
    )
    base = ARM + resource
    version = f"?api-version={API_VERSION}"
    agent_client_ids = tuple(dict.fromkeys((args.agent_client_id, *args.additional_agent_client_id)))
    api_policy = policy(args.tenant_id, args.api_client_id, agent_client_ids)

    with AzureCliCredential(subscription=args.subscription_id) as credential:
        def call(path="", method="GET", body=None):
            token = credential.get_token(f"{ARM}/.default").token
            headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
            if method == "PUT":
                headers["If-Match"] = "*"
            request = Request(
                base + path + version, method=method, headers=headers,
                data=json.dumps(body).encode() if body is not None else None,
            )
            with urlopen(request, timeout=40) as response:
                payload = response.read()
                return json.loads(payload) if payload else {}

        deadline = time.monotonic() + args.wait_minutes * 60
        last_report = None
        while True:
            service = call()["properties"]
            state = service.get("provisioningState")
            if state == "Succeeded" and service.get("gatewayUrl"):
                break
            if state in {"Failed", "Canceled"}:
                raise RuntimeError(f"APIM provisioning ended in state {state}")
            if time.monotonic() >= deadline:
                raise TimeoutError(f"APIM gateway is still in state {state}")
            if last_report is None or time.monotonic() - last_report >= 60:
                print(f"APIM provisioning state {state}", flush=True)
                last_report = time.monotonic()
            time.sleep(20)

        rest_path = f"/apis/{REST_API}"
        mcp_path = f"/apis/{MCP_API}"
        operation_path = f"{rest_path}/operations/{TOOL}"
        call(rest_path, "PUT", {"properties": {
            "displayName": "Delegated REST profile", "path": REST_API, "protocols": ["https"],
            "type": "http", "serviceUrl": args.function_origin, "subscriptionRequired": False,
        }})
        call(f"{rest_path}/policies/policy", "PUT", api_policy)
        call(operation_path, "PUT", {"properties": {
            "displayName": "Get current user", "method": "GET", "urlTemplate": "/api/me",
            "description": "Returns the signed-in user's profile from a delegated access token.",
        }})
        call(f"{rest_path}/operations/list_products", "PUT", PRODUCTS_OPERATION)
        call(mcp_path, "PUT", {"properties": {
            "displayName": "Delegated REST profile MCP", "path": MCP_API, "protocols": ["https"],
            "type": "mcp", "subscriptionRequired": False,
        }})
        call(f"{mcp_path}/policies/policy", "PUT", api_policy)
        tools_path = f"{mcp_path}/tools"
        existing = {tool["properties"]["displayName"]: tool for tool in call(tools_path)["value"]}
        for name, (operation, description) in TOOLS.items():
            operation_id = f"{resource}{rest_path}/operations/{operation}"
            tool = existing.get(name)
            if not tool or tool["properties"]["operationId"].casefold() != operation_id.casefold():
                tool_id = tool["name"] if tool else name
                call(f"{tools_path}/{quote(tool_id, safe='')}", "PUT", {"properties": {
                    "displayName": name, "description": description, "operationId": operation_id,
                }})
        bindings = {
            tool["properties"]["displayName"]: tool["properties"]["operationId"].rsplit("/", 1)[-1]
            for tool in call(tools_path)["value"]
        }
        if any(bindings.get(name) != operation for name, (operation, _) in TOOLS.items()):
            raise RuntimeError("APIM did not bind both expected REST operations")
        return f"{service['gatewayUrl'].rstrip('/')}/{MCP_API}/mcp"


def main() -> None:
    parser = argparse.ArgumentParser(description="Expose the Entra-protected profile and products REST operations as APIM MCP tools")
    for field in ("subscription-id", "tenant-id", "api-client-id", "agent-client-id"):
        parser.add_argument(f"--{field}", type=lambda value: str(UUID(value)), required=True)
    parser.add_argument("--additional-agent-client-id", action="append", default=[], type=lambda value: str(UUID(value)))
    for field in ("resource-group", "apim-name", "function-origin"):
        parser.add_argument(f"--{field}", required=True)
    parser.add_argument("--wait-minutes", type=int, default=60)
    args = parser.parse_args()
    origin = urlsplit(args.function_origin)
    if (
        origin.scheme != "https" or not origin.hostname or origin.username is not None
        or origin.query or origin.fragment or origin.path not in {"", "/"}
    ):
        parser.error("--function-origin must be the Function App's HTTPS origin")
    args.function_origin = args.function_origin.rstrip("/")
    print(configure(args))


if __name__ == "__main__":
    main()
