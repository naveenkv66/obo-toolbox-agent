# Direct MCP with Foundry Toolbox

This reference is standalone. The signed-in terminal client calls `obo-poc-hosted-agent`. The agent invokes `get_current_user` through `obo-poc-toolbox`. Foundry requests a delegated `UserContext.Read` token and sends it directly to the Azure Functions MCP endpoint.

| Open | Responsibility |
| --- | --- |
| [hosted-agent](hosted-agent) | Responses host, profile instructions, Toolbox integration, and deployment |
| [restapi-mcp](restapi-mcp) | Native Azure Functions MCP server and `GET /api/me` |
| [interactive-client](interactive-client) | Microsoft browser sign-in and chat |
| [config](config) | Deployment settings and Foundry/Entra setup helpers |
| [deployment.ipynb](deployment.ipynb) | Create or reuse Function App infrastructure, publish the API, and deploy an agent version |
| [configuration.ipynb](configuration.ipynb) | Blueprint access, project connection, Toolbox, Entra permissions, and consent |

## Run the existing deployment

From this folder, install the client dependencies and open the [configuration notebook](configuration.ipynb) in the same Python environment. Run only the setup steps your deployment still needs.

```powershell
python -m pip install -r interactive-client/requirements.txt
python interactive-client/main.py
```

Ask **Show my profile**, complete Microsoft sign-in, and approve the profile tool if prompted. Use `/exit` to quit. The client requests `access_agent` for the Blueprint in [config/direct_mcp_config.py](config/direct_mcp_config.py). The configuration notebook reads the same settings.

To chat in Jupyter or VS Code, open [interactive-client/chat.ipynb](interactive-client/chat.ipynb). Run **Connect**, then edit and rerun **Send a message** for each follow-up.

## Deploy the API and agent

After deploying, call `GET /api/health` on the Function App without a token. It returns `{"status":"ok"}` with HTTP 200.

Run [deployment.ipynb](deployment.ipynb) section by section. Step 2 publishes the Function API and checks its health route. Step 3 deploys the hosted agent and authorizes its runtime identity to call the API. The notebook reuses the existing Foundry project, model, and Entra registrations. Use the final cell’s Blueprint ID and MCP URL when you run the separate [configuration notebook](configuration.ipynb), especially after recreating the agent or Function App.

1. Provision a Python Azure Function App and a single-tenant Entra API registration with the delegated `UserContext.Read` scope. Require Microsoft Entra authentication on the Function App. Configure the audience, tenant, delegated scope, and allowed runtime agent application ID using the [settings template](restapi-mcp/local.settings.example.json). Publish from `restapi-mcp` using Azure Functions Core Tools. The reference Function App is `func-obo-6590`.
2. Install [hosted-agent/requirements.txt](hosted-agent/requirements.txt), sign in to Azure CLI, and run `python hosted-agent/deploy.py` from this folder. The script targets the reference Foundry project unless you supply `--project-endpoint`.
3. For a new deployment, update [config/direct_mcp_config.py](config/direct_mcp_config.py) with your resources and use [configuration.ipynb](configuration.ipynb) to configure the connection and Toolbox. The project connection targets the Function App's `/runtime/webhooks/mcp` endpoint and uses `AgentOnBehalfOfUser`.

[Microsoft Learn — Connect a Functions MCP server to Foundry](https://learn.microsoft.com/en-us/azure/azure-functions/functions-mcp-foundry-tools) · [Foundry user delegation](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/configure-user-delegation)
