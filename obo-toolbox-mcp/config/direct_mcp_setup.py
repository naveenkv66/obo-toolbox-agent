"""Foundry and Entra configuration for Direct Azure Functions MCP."""

import json
import os
import shutil
import subprocess
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from azure.core.exceptions import ClientAuthenticationError
from azure.identity import AzureCliCredential

from direct_mcp_config import AgentTarget, PUBLIC_CLIENT_ID, SUBSCRIPTION_ID, TENANT_ID


ARM = "https://management.azure.com"
FOUNDRY = "https://ai.azure.com"
GRAPH = "https://graph.microsoft.com"


def sign_in() -> AzureCliCredential:
    azure_cli = shutil.which("az")
    if not azure_cli:
        raise RuntimeError("Install Azure CLI or add it to PATH, then restart the notebook kernel.")

    credential = AzureCliCredential(subscription=SUBSCRIPTION_ID)
    try:
        credential.get_token(f"{ARM}/.default")
    except ClientAuthenticationError:
        print("Complete Azure sign-in in the Microsoft window.", flush=True)
        subprocess.run(
            [azure_cli, "login", "--tenant", TENANT_ID, "--output", "none"],
            env={**os.environ, "AZURE_CORE_LOGIN_EXPERIENCE_V2": "off"},
            check=True,
        )
        credential.get_token(f"{ARM}/.default")

    signed_in_tenant = subprocess.check_output(
        [azure_cli, "account", "show", "--subscription", SUBSCRIPTION_ID, "--query", "tenantId", "-o", "tsv"],
        text=True,
    ).strip()
    if signed_in_tenant.lower() != TENANT_ID:
        raise RuntimeError(f"Subscription belongs to tenant {signed_in_tenant}. Expected {TENANT_ID}.")

    credential.get_token(f"{FOUNDRY}/.default")
    print(f"Azure CLI sign-in verified for tenant {TENANT_ID} and subscription {SUBSCRIPTION_ID}.")
    return credential


class AgentSetup:
    def __init__(self, target: AgentTarget, credential: AzureCliCredential):
        self.target = target
        self.credential = credential

    def request(self, audience, url, method="GET", payload=None, *, missing_ok=False):
        token = self.credential.get_token(f"{audience}/.default").token
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
        if payload is not None:
            headers["Content-Type"] = "application/json"
        if audience == GRAPH:
            headers["OData-Version"] = "4.0"
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        try:
            with urlopen(Request(url, data=body, headers=headers, method=method), timeout=60) as response:
                data = response.read()
                return json.loads(data) if data else None
        except HTTPError as error:
            if missing_ok and error.code == 404:
                return None
            message = error.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"{method} {url} returned HTTP {error.code}\n{message}") from None

    def verify_agent_blueprint(self):
        agent = self.request(FOUNDRY, f"{self.target.agent_url}?api-version=v1")
        schemes = {item["type"] for item in agent["agent_endpoint"]["authorization_schemes"]}
        deployed_id = agent["blueprint"]["client_id"]
        if deployed_id != self.target.blueprint_id:
            raise RuntimeError(
                f"Update blueprint_id in config/direct_mcp_config.py to {deployed_id!r}, "
                "then rerun Show deployment settings and Step 0."
            )
        if "AgentBlueprint" not in schemes:
            raise RuntimeError("Enable Agent blueprint access in Foundry and rerun this cell.")
        print("Active authorization schemes:", ", ".join(sorted(schemes)))
        print("Blueprint client ID:", self.target.blueprint_id)
        print("Agent identity object ID:", agent["instance_identity"]["principal_id"])

    def ensure_connection(self):
        target = self.target
        url = f"{ARM}{target.connection_id}?api-version=2025-12-01"
        properties = {
            "category": "RemoteTool",
            "target": target.mcp_url,
            "authType": "AgentOnBehalfOfUser",
            "scopes": [f"api://{target.api_app_id}/{target.scope_name}"],
        }

        def matches(connection):
            current = connection["properties"] if connection else {}
            return (
                all(current.get(key) == value for key, value in properties.items())
                and (current.get("metadata") or {}).get("type") == "generic_mcp"
            )

        connection = self.request(ARM, url, missing_ok=True)
        if not matches(connection):
            self.request(ARM, url, "PUT", {"properties": {**properties, "metadata": {"type": "generic_mcp"}}})
            connection = self.request(ARM, url)
        if not matches(connection):
            raise RuntimeError("The saved connection does not match the requested OBO configuration.")
        print("Connection verified:", target.connection_name, properties["authType"])

    def ensure_toolbox(self, *, require_approval: str):
        if require_approval not in {"always", "never"}:
            raise ValueError("Tool approval must be 'always' or 'never'.")
        target = self.target
        url = f"{target.toolbox_url}?api-version=v1"
        entry = {
            "type": "mcp",
            "server_label": target.server_label,
            "server_url": target.mcp_url,
            "project_connection_id": target.connection_id,
            "require_approval": require_approval,
        }

        def same_server(tool):
            connection_name = (tool.get("project_connection_id") or "").rsplit("/", 1)[-1]
            return tool.get("type") == "mcp" and (
                tool.get("server_label") == target.server_label or connection_name == target.connection_name
            )

        def matches(tool):
            return same_server(tool) and all(
                tool.get(key) == value for key, value in entry.items() if key != "project_connection_id"
            ) and (tool.get("project_connection_id") or "").casefold() == target.connection_id.casefold()

        toolbox = self.request(FOUNDRY, url, missing_ok=True) or {}
        version = toolbox.get("default_version")
        current = self.request(FOUNDRY, f"{target.toolbox_url}/versions/{version}?api-version=v1") if version else {}
        tools = current.get("tools", [])
        entries = [tool for tool in tools if same_server(tool)]
        if len(entries) != 1 or not matches(entries[0]):
            definition = {
                "description": current.get("description") or f"Delegated MCP tools for {target.agent_name}",
                "tools": [tool for tool in tools if not same_server(tool)] + [entry],
            }
            definition.update({key: current[key] for key in ("policies", "skills") if current.get(key) is not None})
            created = self.request(FOUNDRY, f"{target.toolbox_url}/versions?api-version=v1", "POST", definition)
            version = created["version"]
            if self.request(FOUNDRY, url).get("default_version") != version:
                self.request(FOUNDRY, url, "PATCH", {"default_version": version})

        selected = self.request(FOUNDRY, url)["default_version"]
        saved = self.request(FOUNDRY, f"{target.toolbox_url}/versions/{selected}?api-version=v1")
        if selected != version or not any(matches(tool) for tool in saved["tools"]):
            raise RuntimeError("The expected Toolbox version and connection are not active.")
        print("Verified Toolbox:", target.toolbox_name, "default version:", selected)

    def _lookup_app(self, collection, app_id, fields):
        query = urlencode({"$filter": f"appId eq '{app_id}'", "$select": fields})
        matches = self.request(GRAPH, f"{GRAPH}/v1.0/{collection}?{query}")["value"]
        if len(matches) != 1:
            raise RuntimeError(f"Expected one {collection} entry for {app_id}. Found {len(matches)}.")
        return matches[0]

    def _application(self, app_id):
        return self._lookup_app("applications", app_id, "id,api")

    def _declare_scope(self, application_url, resource_app_id, resource, scope_name):
        scopes = resource.get("api", {}).get("oauth2PermissionScopes", [])
        scope_id = next(scope["id"] for scope in scopes if scope["value"] == scope_name and scope["isEnabled"])
        permission = {"id": scope_id, "type": "Scope"}
        read_url = f"{application_url}?$select=requiredResourceAccess"
        entries = self.request(GRAPH, read_url).get("requiredResourceAccess") or []
        entry = next((item for item in entries if item["resourceAppId"] == resource_app_id), None)
        if entry is None:
            entry = {"resourceAppId": resource_app_id, "resourceAccess": []}
            entries.append(entry)
        if permission not in entry["resourceAccess"]:
            entry["resourceAccess"].append(permission)
            self.request(GRAPH, application_url, "PATCH", {"requiredResourceAccess": entries})

        saved = self.request(GRAPH, read_url)["requiredResourceAccess"]
        if not any(item["resourceAppId"] == resource_app_id and permission in item["resourceAccess"] for item in saved):
            raise RuntimeError(f"Delegated permission {scope_name} was not saved.")
        print("Verified delegated permission declaration:", scope_name)

    def declare_permissions(self):
        target = self.target
        blueprint = self._application(target.blueprint_id)
        rest_api = self._application(target.api_app_id)
        client = self._application(PUBLIC_CLIENT_ID)
        blueprint_url = f"{GRAPH}/v1.0/applications/{blueprint['id']}/microsoft.graph.agentIdentityBlueprint"
        self._declare_scope(blueprint_url, target.api_app_id, rest_api, target.scope_name)
        self._declare_scope(f"{GRAPH}/v1.0/applications/{client['id']}", target.blueprint_id, blueprint, "access_agent")

    def ensure_scope_inheritance(self):
        target = self.target
        blueprint_id = self._application(target.blueprint_id)["id"]
        url = f"{GRAPH}/beta/applications/{blueprint_id}/microsoft.graph.agentIdentityBlueprint/inheritablePermissions"

        def inheritance():
            entries = self.request(GRAPH, url)["value"]
            return next((item["inheritableScopes"] for item in entries if item["resourceAppId"] == target.api_app_id), None)

        current = inheritance()
        if current is None:
            self.request(GRAPH, url, "POST", {
                "resourceAppId": target.api_app_id,
                "inheritableScopes": {"@odata.type": "#microsoft.graph.enumeratedScopes", "scopes": [target.scope_name]},
            })
        elif current.get("kind") != "allAllowed" and target.scope_name not in current.get("scopes", []):
            self.request(GRAPH, f"{url}/{target.api_app_id}", "PATCH", {
                "inheritableScopes": {
                    "@odata.type": "#microsoft.graph.enumeratedScopes",
                    "scopes": [*current.get("scopes", []), target.scope_name],
                },
            })

        saved = inheritance() or {}
        if saved.get("kind") != "allAllowed" and target.scope_name not in saved.get("scopes", []):
            raise RuntimeError(f"{target.scope_name} is missing from the Blueprint inheritance rules.")
        print("Verified scope inheritance for", target.scope_name)

    def _grant_admin_consent(self, client_id, resource_id, scope):
        url = f"{GRAPH}/v1.0/oauth2PermissionGrants"
        query = urlencode({"$filter": f"clientId eq '{client_id}' and resourceId eq '{resource_id}'"})

        def grant():
            entries = self.request(GRAPH, f"{url}?{query}")["value"]
            return next((item for item in entries if item["consentType"] == "AllPrincipals"), None)

        existing = grant()
        if existing is None:
            self.request(GRAPH, url, "POST", {
                "clientId": client_id,
                "resourceId": resource_id,
                "consentType": "AllPrincipals",
                "scope": scope,
            })
        else:
            scopes = existing["scope"].split()
            if scope not in scopes:
                self.request(GRAPH, f"{url}/{existing['id']}", "PATCH", {"scope": " ".join([*scopes, scope])})

        verified = grant()
        if not verified or scope not in verified["scope"].split():
            raise RuntimeError(f"Entra has not returned the {scope} grant yet. Wait briefly and rerun this cell.")
        print(f"Verified tenant admin consent for {scope}.")

    def grant_admin_consent(self):
        target = self.target
        public = self._lookup_app("servicePrincipals", PUBLIC_CLIENT_ID, "id")["id"]
        blueprint = self._lookup_app("servicePrincipals", target.blueprint_id, "id")["id"]
        api = self._lookup_app("servicePrincipals", target.api_app_id, "id")["id"]
        self._grant_admin_consent(blueprint, api, target.scope_name)
        self._grant_admin_consent(public, blueprint, "access_agent")
