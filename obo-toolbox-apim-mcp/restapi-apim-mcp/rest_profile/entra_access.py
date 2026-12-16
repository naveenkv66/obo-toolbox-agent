from dataclasses import dataclass
from uuid import UUID

import jwt


class InvalidAccessToken(Exception):
    pass


@dataclass(frozen=True)
class SignedInUser:
    object_id: str
    tenant_id: str
    caller_id: str
    display_name: str | None


class DelegatedAccess:
    def __init__(
        self, tenant_id: str, audience: str, scope: str, caller_id: str | None,
        *, additional_caller_ids: tuple[str, ...] = (),
    ) -> None:
        self.tenant_id = tenant_id
        self.audience = audience
        self.scope = scope
        self.caller_ids = ((caller_id,) if caller_id else ()) + additional_caller_ids
        self.issuer = f"https://login.microsoftonline.com/{tenant_id}/v2.0"
        self.keys = jwt.PyJWKClient(
            f"https://login.microsoftonline.com/{tenant_id}/discovery/v2.0/keys", timeout=5
        )

    def authenticate(self, authorization: str | None) -> tuple[str, SignedInUser]:
        scheme, _, token = (authorization or "").partition(" ")
        if not self.caller_ids or scheme.lower() != "bearer" or not token or len(token) > 16384:
            raise InvalidAccessToken

        try:
            signing_key = self.keys.get_signing_key_from_jwt(token).key
            claims = jwt.decode(
                token,
                signing_key,
                algorithms=["RS256"],
                issuer=self.issuer,
                audience=self.audience,
                options={"require": ["exp", "tid", "oid", "azp", "scp"], "strict_aud": True},
            )
            object_id = str(UUID(claims["oid"]))
        except jwt.PyJWKClientConnectionError:
            raise
        except (jwt.PyJWTError, TypeError, ValueError, AttributeError):
            raise InvalidAccessToken from None

        if (
            claims.get("ver") != "2.0"
            or claims["tid"] != self.tenant_id
            or claims["azp"] not in self.caller_ids
            or claims.get("idtyp") == "app"
            or not isinstance(claims["scp"], str)
            or self.scope not in claims["scp"].split()
        ):
            raise InvalidAccessToken

        display_name = claims.get("name")
        return token, SignedInUser(
            object_id,
            self.tenant_id,
            claims["azp"],
            display_name if isinstance(display_name, str) else None,
        )
