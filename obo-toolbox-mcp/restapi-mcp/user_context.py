import base64
import json
import os
import time
from dataclasses import asdict, dataclass

import jwt
import requests


class AuthenticationError(Exception):
    pass


@dataclass(frozen=True)
class UserContext:
    userId: str
    tenantId: str
    displayName: str | None
    scope: str
    callerApplicationId: str | None
    isDelegated: bool
    authenticationType: str


class UserContextService:
    def __init__(self) -> None:
        self.audience = os.environ.get("API_AUDIENCE", "").rstrip("/")
        self.tenant_id = os.environ.get("TENANT_ID", "")
        self.required_scope = os.environ.get("REQUIRED_SCOPE", "UserContext.Read")
        expected = os.environ.get("EXPECTED_CALLING_APP_IDS", "")
        self.expected_calling_app_ids = {value.strip() for value in expected.split(",") if value.strip()}

    def validate_headers(self, headers) -> dict:
        if not headers:
            raise AuthenticationError("Missing authenticated request headers")

        normalized = {str(k).lower(): str(v) for k, v in headers.items()}
        authorization = normalized.get("authorization", "")
        token = (
            authorization.partition(" ")[2].strip()
            if authorization.lower().startswith("bearer ")
            else normalized.get("x-ms-token-aad-access-token", "").strip()
        )
        if not token:
            raise AuthenticationError("Missing bearer access token")

        return self._validate_token(token)

    def from_claims(self, claims: dict) -> UserContext:
        tenant = claims.get("tid")
        if not tenant:
            raise AuthenticationError("Missing tenant ID claim")
        if tenant != self.tenant_id:
            raise AuthenticationError("Incorrect tenant")

        audience = claims.get("aud")
        if isinstance(audience, list):
            audience_ok = self.audience in audience
        else:
            audience_ok = audience == self.audience
        if not audience_ok:
            raise AuthenticationError("Incorrect token audience")

        if not claims.get("oid"):
            raise AuthenticationError("Missing user object ID")

        scp = claims.get("scp", "")
        scopes = set(str(scp).split())
        if self.required_scope not in scopes:
            raise AuthenticationError("Missing delegated scope")

        if claims.get("idtyp") == "app" or "oid" not in claims:
            raise AuthenticationError("Application-only token rejected")

        caller_app_id = claims.get("azp") or claims.get("appid")
        if not caller_app_id or caller_app_id not in self.expected_calling_app_ids:
            raise AuthenticationError("Unauthorized calling application")

        exp = claims.get("exp")
        if not isinstance(exp, (int, float)) or exp <= time.time():
            raise AuthenticationError("Expired or invalid token")

        return UserContext(
            userId=str(claims["oid"]),
            tenantId=tenant,
            displayName=claims.get("name") or claims.get("preferred_username"),
            scope=self.required_scope,
            callerApplicationId=caller_app_id,
            isDelegated=True,
            authenticationType="MicrosoftEntraId",
        )

    def get_context(self, headers) -> UserContext:
        return self.from_claims(self.validate_headers(headers))

    def _validate_token(self, token: str) -> dict:
        if not self.audience or not self.tenant_id:
            raise AuthenticationError("Server authentication configuration is incomplete")

        unverified = jwt.decode(token, options={"verify_signature": False})
        issuer = unverified.get("iss")
        expected_issuer = f"https://login.microsoftonline.com/{self.tenant_id}/v2.0"
        if issuer != expected_issuer:
            raise AuthenticationError("Incorrect token issuer")

        key_id = jwt.get_unverified_header(token).get("kid")
        openid_config = requests.get(
            f"https://login.microsoftonline.com/{self.tenant_id}/v2.0/.well-known/openid-configuration",
            timeout=10,
        )
        openid_config.raise_for_status()
        jwks_uri = openid_config.json()["jwks_uri"]
        jwks = requests.get(jwks_uri, timeout=10)
        jwks.raise_for_status()
        signing_key = next((key for key in jwks.json()["keys"] if key.get("kid") == key_id), None)
        if not signing_key:
            raise AuthenticationError("Signing key not found")

        try:
            return jwt.decode(
                token,
                jwt.algorithms.RSAAlgorithm.from_jwk(signing_key),
                algorithms=["RS256"],
                audience=self.audience,
                issuer=expected_issuer,
                options={"verify_aud": True, "verify_iss": True, "verify_exp": True},
            )
        except jwt.InvalidTokenError as exc:
            raise AuthenticationError("Invalid access token") from exc
