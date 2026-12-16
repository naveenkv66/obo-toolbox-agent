# REST API through APIM MCP and Foundry Toolbox

This reference is standalone. The signed-in terminal client calls `obo-apim-hosted-agent`. Foundry Toolbox acquires a delegated `RestProfile.Read` token and calls the APIM MCP server. APIM maps `get_current_user` to `GET /api/me` and `listProducts` to `GET /api/products` on the REST Function App.

| Open | Responsibility |
| --- | --- |
| [hosted-agent](hosted-agent) | Responses host, profile and catalog instructions, Toolbox integration, and deployment |
| [restapi-apim-mcp](restapi-apim-mcp) | REST Function App and the script that exposes its operations as MCP tools in APIM |
| [interactive-client](interactive-client) | Microsoft browser sign-in and chat |
| [config](config) | Deployment settings and Foundry/Entra setup helpers |
| [deployment.ipynb](deployment.ipynb) | Create or reuse Function App and APIM infrastructure, publish the API and MCP tools, and deploy an agent version |
| [configuration.ipynb](configuration.ipynb) | Blueprint access, project connection, Toolbox, Entra permissions, and consent |

## Run the existing deployment

From this folder, install the client dependencies and open the [configuration notebook](configuration.ipynb) in the same Python environment. Run only the setup steps your deployment still needs.

```powershell
python -m pip install -r interactive-client/requirements.txt
python interactive-client/main.py
```

Ask **Show my profile** or **List products and prices**. Microsoft sign-in opens after your first message. Use `/exit` to quit. The client requests `access_agent` for Blueprint `4c8725f8-4724-42a4-bfa8-0b25c6d7198b`. Both the client and notebook read [config/apim_mcp_config.py](config/apim_mcp_config.py).

To chat in Jupyter or VS Code, open [interactive-client/chat.ipynb](interactive-client/chat.ipynb). Run **Connect**, then edit and rerun **Send a message** for each follow-up.

## Deploy the REST API, APIM MCP server, and agent

After deploying, call `GET /api/health` directly on the Function App without a token. It returns `{"status":"ok"}` with HTTP 200.

Run [deployment.ipynb](deployment.ipynb) section by section. Step 2 publishes the Function API and checks its health route. Step 3 deploys the hosted agent and authorizes its runtime identity to call the API. The APIM section supports reusing an active instance, creating a billable Developer instance, or recovering a soft-deleted instance when explicitly selected. Use the final cell’s output when you run the separate [configuration notebook](configuration.ipynb).

1. Provision a Python Azure Function App, a supported APIM instance, and a single-tenant Entra API registration with the delegated `RestProfile.Read` scope. Require Microsoft Entra authentication on the Function App. Use the [settings template](restapi-apim-mcp/local.settings.example.json) for the tenant, API audience, and allowed agent application IDs. Publish the Function App from `restapi-apim-mcp`, including `rest_profile/`.
2. Install [hosted-agent/requirements.txt](hosted-agent/requirements.txt), sign in to Azure CLI, and run `python hosted-agent/deploy.py`. Use the returned agent identity client ID in the Function App and APIM allowlists.
3. Run `python restapi-apim-mcp/configure_apim.py --help` for the required deployment arguments. The script creates both REST operations and their MCP tool mappings, and configures APIM token validation. Use `--additional-agent-client-id` for each additional caller you explicitly allow. The reference service is `apim-obo-rest-6590` and serves MCP at `/profile-mcp/mcp`.
4. For a new deployment, update [config/apim_mcp_config.py](config/apim_mcp_config.py) and run [configuration.ipynb](configuration.ipynb). It creates a single `AgentOnBehalfOfUser` connection to APIM and adds it to `obo-apim-toolbox`.
   
[Microsoft Learn — Expose a REST API as MCP through APIM](https://learn.microsoft.com/en-us/azure/api-management/export-rest-mcp-server) · [Foundry user delegation](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/configure-user-delegation)
