import json
import logging

import azure.functions as func

from user_context import AuthenticationError, UserContextService

app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)
service = UserContextService()


def _headers_from_mcp_context(context) -> dict:
    if isinstance(context, str):
        try:
            context = json.loads(context)
        except json.JSONDecodeError:
            context = {}

    if not isinstance(context, dict):
        return {}

    transport = context.get("transport")
    if isinstance(transport, dict):
        properties = transport.get("properties")
        if isinstance(properties, dict) and isinstance(properties.get("headers"), dict):
            return properties["headers"]

    candidates = [context]
    for key in ("transport", "http", "headers", "triggerMetadata", "metadata"):
        value = context.get(key)
        if isinstance(value, dict):
            candidates.append(value)

    for candidate in candidates:
        headers = candidate.get("headers")
        if isinstance(headers, dict):
            return headers

    found = {}
    for key, value in context.items():
        if str(key).lower() in ("authorization", "x-ms-client-principal", "x-ms-token-aad-access-token"):
            found[str(key)] = str(value)
    return found


@app.route(route="health", methods=["GET"])
def health(req: func.HttpRequest) -> func.HttpResponse:
    return func.HttpResponse('{"status":"ok"}', mimetype="application/json")


@app.route(route="me", methods=["GET"])
def get_me(req: func.HttpRequest) -> func.HttpResponse:
    try:
        context = service.get_context(req.headers)
        return func.HttpResponse(json.dumps(context.__dict__), status_code=200, mimetype="application/json")
    except AuthenticationError as exc:
        logging.warning("REST authentication rejected: %s", exc)
        return func.HttpResponse(json.dumps({"error": "Unauthorized"}), status_code=401, mimetype="application/json")


@app.mcp_tool_trigger(
    arg_name="context",
    tool_name="get_current_user",
    description="Returns the authenticated user's identity based on the Microsoft Entra delegated access token received by the MCP server.",
    tool_properties="[]",
)
def get_current_user(context) -> str:
    try:
        headers = _headers_from_mcp_context(context)
        result = service.get_context(headers)
        logging.info("MCP current-user tool completed; tenant=%s delegated=%s", result.tenantId, result.isDelegated)
        return json.dumps(result.__dict__, ensure_ascii=False)
    except AuthenticationError as exc:
        logging.warning("MCP authentication rejected: %s", exc)
        raise PermissionError("Unauthorized") from exc
