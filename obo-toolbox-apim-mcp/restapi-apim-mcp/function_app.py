import os
from uuid import UUID

import azure.functions as func
from fastapi import FastAPI

from rest_profile.routes import create_profile_router


primary_caller = os.environ.get("REST_PROFILE_CALLER_CLIENT_ID", "").strip()
api = FastAPI(title="Delegated profile REST API", docs_url=None, redoc_url=None)
api.include_router(create_profile_router(
    tenant_id=str(UUID(os.environ["TENANT_ID"])),
    api_id=str(UUID(os.environ["REST_API_CLIENT_ID"])),
    caller_id=str(UUID(primary_caller)) if primary_caller else None,
    scope="RestProfile.Read",
    additional_caller_ids=tuple(
        str(UUID(client_id.strip()))
        for client_id in os.environ.get("REST_PROFILE_ADDITIONAL_CALLER_CLIENT_IDS", "").split(",")
        if client_id.strip()
    ),
))

@api.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# The application validates Entra bearer tokens. The Functions binding requires no separate key.
app = func.AsgiFunctionApp(api, http_auth_level=func.AuthLevel.ANONYMOUS, function_name="profile_rest")
