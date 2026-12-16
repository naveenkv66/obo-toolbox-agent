"""Deployment settings for APIM MCP."""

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


APIM_ID = f"{RESOURCE_GROUP_ID}/providers/Microsoft.ApiManagement/service/apim-obo-rest-6590"
MCP_TOOL_OPERATIONS = {"get_current_user": "get_current_user", "listProducts": "list_products"}

TARGET = AgentTarget(
    agent_name="obo-apim-hosted-agent",
    blueprint_id="4c8725f8-4724-42a4-bfa8-0b25c6d7198b",
    connection_name="obo-apim-mcp-connection",
    toolbox_name="obo-apim-toolbox",
    server_label="apim-profile-catalog",
    mcp_url="https://apim-obo-rest-6590.azure-api.net/profile-mcp/mcp",
    api_app_id="b1b2716c-13f3-49b2-a878-44d02b172c65",
    scope_name="RestProfile.Read",
    tool_approval="never",
)
