"""Deployment settings for Direct MCP."""

from dataclasses import dataclass


TENANT_ID = "13a81c5b-1c9a-47e1-8fdd-891ec5885fbc"
SUBSCRIPTION_ID = "67a63877-9ecd-4d2a-b2c2-7cf4047395bb"
RESOURCE_GROUP_ID = f"/subscriptions/{SUBSCRIPTION_ID}/resourceGroups/foundry-obo"
ACCOUNT_NAME = "foundry-proj1"
PROJECT_NAME = "foundry-obo-proj"
PROJECT_ID = f"{RESOURCE_GROUP_ID}/providers/Microsoft.CognitiveServices/accounts/{ACCOUNT_NAME}/projects/{PROJECT_NAME}"
PROJECT_URL = f"https://{ACCOUNT_NAME}.services.ai.azure.com/api/projects/{PROJECT_NAME}"
PUBLIC_CLIENT_ID = "d36cacd7-4ff9-4e5d-adae-de52049f1618"


@dataclass(frozen=True)
class AgentTarget:
    agent_name: str
    blueprint_id: str
    connection_name: str
    toolbox_name: str
    server_label: str
    mcp_url: str
    api_app_id: str
    scope_name: str
    tool_approval: str

    @property
    def agent_url(self) -> str:
        return f"{PROJECT_URL}/agents/{self.agent_name}"

    @property
    def connection_id(self) -> str:
        return f"{PROJECT_ID}/connections/{self.connection_name}"

    @property
    def toolbox_url(self) -> str:
        return f"{PROJECT_URL}/toolboxes/{self.toolbox_name}"

    @property
    def client_settings(self) -> dict[str, str]:
        return {
            "TENANT_ID": TENANT_ID,
            "CLIENT_APP_ID": PUBLIC_CLIENT_ID,
            "AGENT_BLUEPRINT_CLIENT_ID": self.blueprint_id,
            "FOUNDRY_AGENT_ENDPOINT": f"{self.agent_url}/endpoint/protocols/openai/",
        }


TARGET = AgentTarget(
    agent_name="obo-poc-hosted-agent",
    blueprint_id="d66cec1a-7bf3-4bea-b22b-2ee73a3851f3",
    connection_name="obo-poc-mcp-connection",
    toolbox_name="obo-poc-toolbox",
    server_label="user-context-api",
    mcp_url="https://func-obo-6590.azurewebsites.net/runtime/webhooks/mcp",
    api_app_id="e07e3d95-6572-4d1e-8191-9220236fd71a",
    scope_name="UserContext.Read",
    tool_approval="never",
)
