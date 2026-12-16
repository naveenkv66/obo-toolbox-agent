# Foundry Toolbox OBO references

Two standalone projects. Each contains its own hosted agent, API, browser-sign-in client, and configuration notebook.

| Project | Flow | Deploy | Configure | Chat |
| --- | --- | --- | --- | --- |
| [obo-toolbox-mcp](obo-toolbox-mcp/README.md) | Foundry Toolbox calls the Azure Functions MCP endpoint directly | [Deployment](obo-toolbox-mcp/deployment.ipynb) | [Configuration](obo-toolbox-mcp/configuration.ipynb) | [Interactive notebook](obo-toolbox-mcp/interactive-client/chat.ipynb) |
| [obo-toolbox-apim-mcp](obo-toolbox-apim-mcp/README.md) | Foundry Toolbox calls APIM MCP, which invokes the profile and products REST endpoints | [Deployment](obo-toolbox-apim-mcp/deployment.ipynb) | [Configuration](obo-toolbox-apim-mcp/configuration.ipynb) | [Interactive notebook](obo-toolbox-apim-mcp/interactive-client/chat.ipynb) |

Run either client from the workspace root with the existing virtual environment:

```powershell
.\.venv\Scripts\python.exe obo-toolbox-mcp/interactive-client/main.py
.\.venv\Scripts\python.exe obo-toolbox-apim-mcp/interactive-client/main.py
```

