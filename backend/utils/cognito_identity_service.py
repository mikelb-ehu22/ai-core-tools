"""Cognito Identity Pool service — exchanges a User Pool ID token for temporary AWS credentials.

Used when ``COGNITO_IDENTITY_POOL_ID`` is set and ``OIDC_PROVIDER=COGNITO``.
Initialized as ``app.state.cognito_identity_service`` at startup (see main.py).

The two-step flow is:
  1. ``GetId``                  → Identity Pool Identity ID (stable per user)
  2. ``GetCredentialsForIdentity`` → AccessKeyId / SecretKey / SessionToken

The returned credentials are temporary (default TTL: 1 h) and scoped to the
IAM role configured on the Identity Pool's authenticated role.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class AWSTemporaryCredentials:
    """Temporary IAM credentials obtained from Cognito Identity Pool."""

    access_key_id: str
    secret_access_key: str
    session_token: str
    expiration: Optional[datetime] = None


class CognitoIdentityService:
    """Exchanges a validated Cognito User Pool ID token for temporary AWS credentials.

    Relies on ``boto3``; the call is synchronous — wrap it with
    ``asyncio.to_thread`` or ``run_in_executor`` when calling from an
    async FastAPI route.

    Args:
        identity_pool_id: The Identity Pool ID, e.g.
            ``eu-west-1:xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx``.
        region: AWS region of the Identity Pool.
        user_pool_id: Cognito User Pool ID used to build the ``logins`` key.
    """

    def __init__(
        self,
        identity_pool_id: str,
        region: Optional[str],
        user_pool_id: Optional[str],
    ) -> None:
        if not identity_pool_id:
            raise ValueError("identity_pool_id is required")
        if not region:
            raise ValueError("region is required for CognitoIdentityService")
        if not user_pool_id:
            raise ValueError("user_pool_id is required for CognitoIdentityService")

        self.identity_pool_id = identity_pool_id
        self.region = region
        # The logins key is the User Pool issuer URL (without https://)
        self._logins_key = f"cognito-idp.{region}.amazonaws.com/{user_pool_id}"

        # Lazy-import boto3 so the rest of the app is not impacted if the
        # package is not installed and Identity Pool is not configured.
        try:
            import boto3  # noqa: F401 — verify importable at init time
            self._boto3_available = True
        except ImportError:
            self._boto3_available = False
            logger.warning(
                "boto3 is not installed — CognitoIdentityService will not function. "
                "Run: pip install boto3"
            )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get_aws_credentials(self, id_token: str) -> AWSTemporaryCredentials:
        """Exchange a User Pool ID token for temporary AWS IAM credentials.

        Args:
            id_token: The raw Cognito ID token (``session.tokens.idToken``
                from Amplify, or the ``Authorization: Bearer`` value from
                the internal API).

        Returns:
            :class:`AWSTemporaryCredentials` with AccessKeyId, SecretKey,
            SessionToken, and expiration datetime.

        Raises:
            RuntimeError: If boto3 is not available.
            Exception: Propagates boto3 ``ClientError`` on AWS API failures.
        """
        if not self._boto3_available:
            raise RuntimeError(
                "boto3 is not installed. Install it to use CognitoIdentityService."
            )

        import boto3
        from botocore import UNSIGNED
        from botocore.config import Config as _BotoConfig
        from botocore.exceptions import ClientError

        # GetId and GetCredentialsForIdentity are public Cognito Identity
        # endpoints — authentication is provided by the Logins dict (the
        # User Pool ID token).  Using UNSIGNED avoids the need for any
        # server-side IAM credentials.
        client = boto3.client(
            "cognito-identity",
            region_name=self.region,
            config=_BotoConfig(signature_version=UNSIGNED),
        )
        logins = {self._logins_key: id_token}

        try:
            # Step 1: resolve a stable Identity Pool identity for this user.
            get_id_resp = client.get_id(
                IdentityPoolId=self.identity_pool_id,
                Logins=logins,
            )
            identity_id: str = get_id_resp["IdentityId"]
        except ClientError as exc:
            logger.error("Cognito GetId failed: %s", exc)
            raise

        try:
            # Step 2: obtain temporary credentials.
            creds_resp = client.get_credentials_for_identity(
                IdentityId=identity_id,
                Logins=logins,
            )
            creds = creds_resp["Credentials"]
        except ClientError as exc:
            logger.error("Cognito GetCredentialsForIdentity failed: %s", exc)
            raise

        return AWSTemporaryCredentials(
            access_key_id=creds["AccessKeyId"],
            secret_access_key=creds["SecretKey"],
            session_token=creds["SessionToken"],
            expiration=creds.get("Expiration"),  # datetime from boto3
        )
