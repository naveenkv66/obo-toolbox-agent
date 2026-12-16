from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    project_endpoint: str
    model_deployment: str
    toolbox_name: str
    toolbox_endpoint: str | None

    @classmethod
    def from_env(cls) -> "Settings":
        project_endpoint = os.environ.get("FOUNDRY_PROJECT_ENDPOINT", "").rstrip("/")
        model_deployment = os.environ.get("AZURE_AI_MODEL_DEPLOYMENT_NAME", "")
        toolbox_name = os.environ.get("TOOLBOX_NAME") or "obo-apim-toolbox"
        toolbox_endpoint = os.environ.get("TOOLBOX_ENDPOINT") or None

        if not project_endpoint:
            raise RuntimeError("FOUNDRY_PROJECT_ENDPOINT is required")
        if not model_deployment:
            raise RuntimeError("AZURE_AI_MODEL_DEPLOYMENT_NAME is required")
        return cls(project_endpoint, model_deployment, toolbox_name, toolbox_endpoint)
