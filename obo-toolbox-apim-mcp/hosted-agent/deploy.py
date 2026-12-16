import argparse
import json
import os
import tempfile
import time
import zipfile
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import (
    AgentEndpointConfig,
    CodeConfiguration,
    CodeDependencyResolution,
    FixedRatioVersionSelectionRule,
    HostedAgentDefinition,
    ProtocolConfiguration,
    ProtocolVersionRecord,
    ResponsesProtocolConfiguration,
    VersionSelector,
)
from azure.identity import AzureCliCredential


PROJECT_ENDPOINT = "https://foundry-proj1.services.ai.azure.com/api/projects/foundry-obo-proj"
MODEL_DEPLOYMENT = "gpt-6.1-sol"
SOURCE = Path(__file__).resolve().parent
RUNTIME_FILES = ("main.py", "agent.py", "config.py", "requirements.txt")
AGENT_NAME = "obo-apim-hosted-agent"
TOOLBOX_NAME = "obo-apim-toolbox"
DESCRIPTION = "Delegated profile and product queries through the APIM MCP server."


def package_code(destination):
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in RUNTIME_FILES:
            archive.write(SOURCE / name, name)


def wait_until_active(project, version):
    for _ in range(60):
        agent_version = project.agents.get_version(agent_name=AGENT_NAME, agent_version=version)
        state = getattr(agent_version, "status", None)
        print(f"Version {version}: {state}", flush=True)
        if state == "active":
            return
        if state == "failed":
            raise RuntimeError(f"Hosted agent version {version} failed to provision.")
        time.sleep(10)
    raise TimeoutError(f"Hosted agent version {version} did not become active.")


def main():
    parser = argparse.ArgumentParser(description=f"Deploy {AGENT_NAME} to Microsoft Foundry")
    parser.add_argument("--project-endpoint", default=os.environ.get("FOUNDRY_PROJECT_ENDPOINT") or PROJECT_ENDPOINT)
    parser.add_argument("--subscription-id", help="Select the Azure CLI subscription for Foundry authentication.")
    parser.add_argument("--model", default=os.environ.get("AZURE_AI_MODEL_DEPLOYMENT_NAME") or MODEL_DEPLOYMENT)
    parser.add_argument("--toolbox-name", default=os.environ.get("TOOLBOX_NAME") or TOOLBOX_NAME)
    parser.add_argument("--toolbox-endpoint", default=os.environ.get("TOOLBOX_ENDPOINT"))
    args = parser.parse_args()

    environment = {
        "AZURE_AI_MODEL_DEPLOYMENT_NAME": args.model,
        "TOOLBOX_NAME": args.toolbox_name,
        "PYTHONNOUSERSITE": "1",
    }
    if args.toolbox_endpoint:
        environment["TOOLBOX_ENDPOINT"] = args.toolbox_endpoint

    definition = HostedAgentDefinition(
        cpu="1",
        memory="2Gi",
        code_configuration=CodeConfiguration(
            runtime="python_3_13",
            entry_point=["python", "main.py"],
            dependency_resolution=CodeDependencyResolution.REMOTE_BUILD,
        ),
        environment_variables=environment,
        protocol_versions=[ProtocolVersionRecord(protocol="responses", version="2.0.0")],
    )
    with tempfile.TemporaryDirectory() as folder, AzureCliCredential(subscription=args.subscription_id) as credential:
        package = Path(folder) / f"{AGENT_NAME}.zip"
        package_code(package)
        with package.open("rb") as code, AIProjectClient(endpoint=args.project_endpoint, credential=credential) as project:
            created = project.agents.create_version_from_code(
                agent_name=AGENT_NAME, description=DESCRIPTION, definition=definition, code=code,
            )
            version = str(created.version)
            wait_until_active(project, version)
            project.agents.update_details(
                agent_name=AGENT_NAME,
                agent_endpoint=AgentEndpointConfig(
                    version_selector=VersionSelector(version_selection_rules=[
                        FixedRatioVersionSelectionRule(agent_version=created.version, traffic_percentage=100)
                    ]),
                    protocol_configuration=ProtocolConfiguration(responses=ResponsesProtocolConfiguration()),
                ),
            )
            agent = project.agents.get(agent_name=AGENT_NAME).as_dict()
    print(json.dumps({
        "agent": AGENT_NAME,
        "version": version,
        "blueprint": agent.get("blueprint"),
        "agentIdentity": agent.get("instance_identity"),
    }, indent=2, default=str))


if __name__ == "__main__":
    main()
