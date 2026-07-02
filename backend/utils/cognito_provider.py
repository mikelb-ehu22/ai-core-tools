"""Amazon Cognito identity provider — validates Cognito-issued ID tokens."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
import jwt
from jwt import PyJWKClient

from lks_idprovider.models.auth import AuthContext
from lks_idprovider.models.errors.provider import ProviderError
from lks_idprovider.models.identity import User
from lks_idprovider.models.role import Role
from lks_idprovider.models.token import TokenInfo, TokenValidationResult
from lks_idprovider.types.enums import TokenType

from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class CognitoConfig:
    """Configuration for Amazon Cognito JWT validation."""

    region: str
    user_pool_id: str
    client_id: str
    validate_audience: bool = True
    validate_issuer: bool = True
    leeway: int = 0

    @property
    def issuer(self) -> str:
        return f"https://cognito-idp.{self.region}.amazonaws.com/{self.user_pool_id}"

    @property
    def jwks_uri(self) -> str:
        return f"{self.issuer}/.well-known/jwks.json"


class CognitoProvider:
    """Amazon Cognito implementation of the IdentityProvider protocol.

    Validates Cognito-issued ID tokens using the JWKS endpoint. Designed
    to be a drop-in replacement for ``EntraIDProvider`` when the operator
    configures ``OIDC_PROVIDER=COGNITO``.
    """

    def __init__(self, config: CognitoConfig) -> None:
        self.config = config
        self._jwks_client: Optional[PyJWKClient] = None

    async def __aenter__(self) -> "CognitoProvider":
        self._jwks_client = PyJWKClient(
            self.config.jwks_uri,
            cache_keys=True,
            max_cached_keys=10,
        )
        return self

    async def __aexit__(self, *_: Any) -> None:
        # PyJWKClient has no async close; nothing to tear down.
        pass

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _ensure_jwks_client(self) -> None:
        if self._jwks_client is None:
            self._jwks_client = PyJWKClient(
                self.config.jwks_uri,
                cache_keys=True,
                max_cached_keys=10,
            )

    def _decode_unverified(self, token: str) -> dict[str, Any]:
        return jwt.decode(token, options={"verify_signature": False})

    def _check_audience(self, claims: dict[str, Any]) -> Optional[str]:
        """Return an error string when audience is invalid, None when valid."""
        if not self.config.validate_audience:
            return None
        aud = claims.get("aud")
        if aud != self.config.client_id:
            return (
                f"Invalid audience: {aud!r}. "
                f"Expected Cognito client_id {self.config.client_id!r}."
            )
        return None

    def _check_token_use(self, claims: dict[str, Any]) -> Optional[str]:
        """Reject non-ID tokens early (Cognito embeds a token_use claim)."""
        token_use = claims.get("token_use")
        if token_use and token_use != "id":
            return f"Invalid token_use: {token_use!r}. Only 'id' tokens are accepted."
        return None

    # ------------------------------------------------------------------
    # IdentityProvider protocol implementation
    # ------------------------------------------------------------------

    async def health_check(self) -> dict[str, str]:
        """Verify that the Cognito JWKS endpoint is reachable."""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(self.config.jwks_uri)
                response.raise_for_status()
            return {"status": "healthy", "provider": "cognito"}
        except Exception as exc:
            return {"status": "unhealthy", "error": str(exc)}

    async def get_provider_info(self) -> dict[str, Any]:
        """Return metadata about this Cognito provider instance."""
        return {
            "name": "cognito",
            "display_name": "Amazon Cognito",
            "version": "1.0.0",
            "region": self.config.region,
            "user_pool_id": self.config.user_pool_id,
            "issuer": self.config.issuer,
            "supports_user_tokens": True,
            "supports_app_tokens": False,
        }

    async def validate_token(self, token: str) -> TokenValidationResult:
        """Validate a Cognito-issued ID token against the user pool's JWKS."""
        try:
            claims = self._decode_unverified(token)

            if error := self._check_audience(claims):
                return TokenValidationResult(is_valid=False, error=error)

            if error := self._check_token_use(claims):
                return TokenValidationResult(is_valid=False, error=error)

            self._ensure_jwks_client()
            signing_key = self._jwks_client.get_signing_key_from_jwt(token)  # type: ignore[union-attr]

            decode_kwargs: dict[str, Any] = {
                "algorithms": ["RS256"],
                "leeway": self.config.leeway,
            }
            if self.config.validate_audience:
                decode_kwargs["audience"] = self.config.client_id
            if self.config.validate_issuer:
                decode_kwargs["issuer"] = self.config.issuer

            verified: dict[str, Any] = jwt.decode(
                token,
                signing_key.key,
                **decode_kwargs,
            )

            exp = verified.get("exp")
            iat = verified.get("iat")
            token_info = TokenInfo(
                token=token,
                token_type=TokenType.ID_TOKEN,
                expires_at=(
                    datetime.fromtimestamp(exp, tz=timezone.utc) if exp else None
                ),
                issued_at=(
                    datetime.fromtimestamp(iat, tz=timezone.utc) if iat else None
                ),
                issuer=verified.get("iss"),
                audience=verified.get("aud"),
                subject=verified.get("sub"),
                scopes=[],
            )
            return TokenValidationResult(is_valid=True, token_info=token_info)

        except (
            jwt.ExpiredSignatureError,
            jwt.InvalidAudienceError,
            jwt.InvalidIssuerError,
            jwt.InvalidSignatureError,
            jwt.DecodeError,
            jwt.PyJWKClientError,
        ) as err:
            return TokenValidationResult(is_valid=False, error=str(err))
        except Exception as exc:
            raise ProviderError(f"Cognito token validation error: {exc}") from exc

    async def get_user_info(self, token: str) -> User:
        """Extract user identity from a Cognito ID token's claims."""
        try:
            claims = self._decode_unverified(token)
            username = (
                claims.get("cognito:username")
                or claims.get("email")
                or claims.get("sub")
                or ""
            )
            name = (
                claims.get("name")
                or f"{claims.get('given_name', '')} {claims.get('family_name', '')}".strip()
                or claims.get("email")
                or username
            )
            return User(
                id=claims.get("sub") or "",
                username=username,
                email=claims.get("email"),
                name=name,
                first_name=claims.get("given_name"),
                last_name=claims.get("family_name"),
            )
        except Exception as exc:
            raise ProviderError(
                f"Cannot extract user info from Cognito token: {exc}"
            ) from exc

    async def get_user_roles(self, token: str) -> list[Role]:
        """Cognito does not map to lks roles natively; returns empty list."""
        return []

    async def get_auth_context(self, token: str) -> AuthContext:
        """Build a full AuthContext from a Cognito ID token."""
        validation = await self.validate_token(token)
        if not validation.is_valid or not validation.token_info:
            raise ProviderError(f"Invalid Cognito token: {validation.error}")

        user = await self.get_user_info(token)
        roles = await self.get_user_roles(token)

        return AuthContext(
            identity=user,
            roles=roles,
            token_expires_at=validation.token_info.expires_at,
            refresh_expires_at=None,
            provider="cognito",
            scopes=validation.token_info.scopes,
            token_info=validation.token_info,
        )


def get_cognito_config() -> CognitoConfig:
    """Build CognitoConfig from environment variables.

    Raises:
        ValueError: If required env vars are missing when AICT_LOGIN=OIDC.
    """
    region = os.getenv("COGNITO_REGION")
    user_pool_id = os.getenv("COGNITO_USER_POOL_ID")
    client_id = os.getenv("COGNITO_CLIENT_ID")

    if not region or not user_pool_id or not client_id:
        raise ValueError(
            "Missing required Cognito configuration for OIDC authentication. "
            "Set COGNITO_REGION, COGNITO_USER_POOL_ID, and COGNITO_CLIENT_ID "
            "environment variables."
        )

    config = CognitoConfig(
        region=region,
        user_pool_id=user_pool_id,
        client_id=client_id,
        validate_audience=os.getenv("COGNITO_VALIDATE_AUDIENCE", "true").lower() == "true",
        validate_issuer=os.getenv("COGNITO_VALIDATE_ISSUER", "true").lower() == "true",
        leeway=int(os.getenv("COGNITO_LEEWAY", "0")),
    )

    logger.info(
        f"Cognito config created: region={region}, "
        f"user_pool_id={user_pool_id}, client_id={client_id}"
    )
    return config
