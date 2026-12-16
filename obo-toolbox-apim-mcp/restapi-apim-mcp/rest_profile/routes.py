from typing import Annotated

import jwt
from fastapi import APIRouter, HTTPException, Response, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from .entra_access import DelegatedAccess, InvalidAccessToken, SignedInUser


PROFILE_SCOPE = "UserContext.Read"
NO_STORE = {"Cache-Control": "no-store"}


class Profile(BaseModel):
    userId: str
    tenantId: str
    displayName: str | None
    scope: str
    callerApplicationId: str
    isDelegated: bool
    authenticationType: str


class Product(BaseModel):
    id: str
    name: str
    priceInCents: int
    currency: str


SAMPLE_PRODUCTS = (
    Product(id="P001", name="Wireless Mouse", priceInCents=2499, currency="USD"),
    Product(id="P002", name="USB-C Hub", priceInCents=3999, currency="USD"),
    Product(id="P003", name="Laptop Stand", priceInCents=3499, currency="USD"),
)


bearer = HTTPBearer(auto_error=False)
Credentials = Annotated[HTTPAuthorizationCredentials | None, Security(bearer)]


def authenticate(access: DelegatedAccess, credentials: HTTPAuthorizationCredentials | None) -> tuple[str, SignedInUser]:
    authorization = f"{credentials.scheme} {credentials.credentials}" if credentials else None
    try:
        return access.authenticate(authorization)
    except InvalidAccessToken:
        raise HTTPException(401, "A valid delegated access token is required",
                            headers={**NO_STORE, "WWW-Authenticate": "Bearer"}) from None
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(503, "Entra signing keys are temporarily unavailable", headers=NO_STORE) from None


def create_profile_router(
    tenant_id: str, api_id: str, caller_id: str | None, *, scope: str = PROFILE_SCOPE,
    additional_caller_ids: tuple[str, ...] = (),
) -> APIRouter:
    profile_access = DelegatedAccess(
        tenant_id, api_id, scope, caller_id, additional_caller_ids=additional_caller_ids,
    )
    router = APIRouter()

    @router.get("/api/me", operation_id="get_current_user", summary="Get the signed-in user's profile")
    def get_current_user(response: Response, credentials: Credentials) -> Profile:
        _, user = authenticate(profile_access, credentials)
        response.headers["Cache-Control"] = "no-store"
        return Profile(
            userId=user.object_id,
            tenantId=user.tenant_id,
            displayName=user.display_name,
            scope=scope,
            callerApplicationId=user.caller_id,
            isDelegated=True,
            authenticationType="MicrosoftEntraId",
        )

    @router.get("/api/products", operation_id="list_products", summary="List sample products")
    def list_products(response: Response, credentials: Credentials) -> list[Product]:
        authenticate(profile_access, credentials)
        response.headers["Cache-Control"] = "no-store"
        return list(SAMPLE_PRODUCTS)

    return router


