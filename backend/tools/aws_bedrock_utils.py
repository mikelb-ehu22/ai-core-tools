"""Helpers for AWS Bedrock credential handling.

Bedrock needs three pieces of information that don't map onto the single
``api_key`` column shared by every other provider:

* ``aws_access_key_id`` and ``aws_region`` \u2014 stored as JSON in the
  service's ``extra_config`` column (non-secret identifiers).
* ``aws_secret_access_key`` \u2014 stored in the standard ``api_key`` column so
  it reuses the existing masking / placeholder machinery.

This module is intentionally dependency-free (no SQLAlchemy, no LangChain)
so both the runtime builders (``aiServiceTools`` / ``embeddingTools``) and
the listing adapter can import it without circular-import risk.
"""

from __future__ import annotations

import json
from typing import Any, Optional

# Default region used when a service has no region configured. Bedrock is
# most widely available in us-east-1.
DEFAULT_BEDROCK_REGION = "us-east-1"


def parse_extra_config(raw: Any) -> dict:
    """Parse a service ``extra_config`` value into a dict.

    Accepts a JSON string, an already-parsed dict, or ``None``. Anything
    malformed degrades to an empty dict rather than raising \u2014 a bad
    config should surface as a clear "missing credentials" error later,
    not a JSON traceback.
    """
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except (json.JSONDecodeError, ValueError):
            return {}
    return {}


def build_extra_config(
    aws_access_key_id: Optional[str],
    aws_region: Optional[str],
    aws_session_token: Optional[str] = None,
) -> Optional[str]:
    """Serialise the non-secret Bedrock fields into an ``extra_config`` JSON string.

    Returns ``None`` when all fields are empty so the column stays NULL
    for non-Bedrock services.  ``aws_session_token`` is transient — only
    included when building a one-shot test-connection config, never stored
    in the database via the normal create/update path.
    """
    data = {}
    if aws_access_key_id:
        data["aws_access_key_id"] = aws_access_key_id.strip()
    if aws_region:
        data["aws_region"] = aws_region.strip()
    if aws_session_token:
        data["aws_session_token"] = aws_session_token.strip()
    return json.dumps(data) if data else None


def resolve_bedrock_credentials(service) -> dict:
    """Build the boto3/LangChain kwargs for a Bedrock-backed service.

    ``service`` may be an ORM model or any object exposing ``api_key`` and
    ``extra_config`` attributes (e.g. the MockAIService used by the
    connection tester).
    """
    cfg = parse_extra_config(getattr(service, "extra_config", None))
    region = (cfg.get("aws_region") or "").strip() or DEFAULT_BEDROCK_REGION
    access_key_id = (cfg.get("aws_access_key_id") or "").strip()
    secret_access_key = (getattr(service, "api_key", None) or "").strip()
    session_token = (cfg.get("aws_session_token") or "").strip() or None

    creds = {"region_name": region}
    if access_key_id:
        creds["aws_access_key_id"] = access_key_id
    if secret_access_key:
        creds["aws_secret_access_key"] = secret_access_key
    if session_token:
        creds["aws_session_token"] = session_token
    return creds


def resolve_bedrock_credentials_from_identity_pool(
    identity_pool_creds: dict,
    fallback_region: Optional[str] = None,
) -> dict:
    """Build boto3/LangChain kwargs from Cognito Identity Pool temporary credentials.

    Replaces the static ``resolve_bedrock_credentials`` step when the user is
    authenticated via Cognito and an Identity Pool is configured.  The dict
    accepted here matches the ``user_context["aws_identity_pool_creds"]`` key
    set by the chat router.

    Args:
        identity_pool_creds: Dict with keys ``access_key_id``, ``secret_access_key``,
            and ``session_token`` (as produced by :class:`CognitoIdentityService`).
        fallback_region: AWS region to use when not supplied in the creds dict.
            Falls back to :data:`DEFAULT_BEDROCK_REGION` when also absent.

    Returns:
        Dict ready to be unpacked as ``**kwargs`` into ``ChatBedrockConverse``.
    """
    region = (
        identity_pool_creds.get("region_name")
        or fallback_region
        or DEFAULT_BEDROCK_REGION
    )
    return {
        "region_name": region,
        "aws_access_key_id": identity_pool_creds["access_key_id"],
        "aws_secret_access_key": identity_pool_creds["secret_access_key"],
        "aws_session_token": identity_pool_creds["session_token"],
    }
