"""Amazon Bedrock AgentCore Runtime deployment service.

Manages the lifecycle of AgentCore Runtime deployments:
  - CreateAgentRuntime  → register a new runtime
  - UpdateAgentRuntime  → update an existing one
  - GetAgentRuntime     → read live status from AWS
  - DeleteAgentRuntime  → de-register (best-effort)

IAM role is auto-created if agentcore_role_arn is not provided.

Minimum IAM permissions on the AIService key:
  bedrock-agentcore:CreateAgentRuntime
  bedrock-agentcore:UpdateAgentRuntime
  bedrock-agentcore:GetAgentRuntime
  bedrock-agentcore:DeleteAgentRuntime
  iam:CreateRole            (only needed for auto role creation)
  iam:PutRolePolicy         (only needed for auto role creation)
  iam:GetRole               (only needed for auto role creation)
  iam:DeleteRolePolicy      (only needed for auto role cleanup on delete)
  iam:DeleteRole            (only needed for auto role cleanup on delete)
  iam:PassRole
  ecr:GetAuthorizationToken
"""
from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from tools.aws_bedrock_utils import resolve_bedrock_credentials, DEFAULT_BEDROCK_REGION
from utils.logger import get_logger

logger = get_logger(__name__)

_AGENTCORE_CONTROL_SERVICE = "bedrock-agentcore-control"
_AUTO_ROLE_PREFIX = "mattin-agentcore-agent-"
_AUTO_POLICY_NAME = "MattinAgentCorePolicy"


# ---------------------------------------------------------------------------
# boto3 client helpers
# ---------------------------------------------------------------------------

def _boto_creds(ai_service):
    """Return (creds_dict, region) from the AIService."""
    creds = resolve_bedrock_credentials(ai_service)
    region = creds.pop("region_name", DEFAULT_BEDROCK_REGION)
    return creds, region


def _agentcore_client(ai_service):
    import boto3
    creds, region = _boto_creds(ai_service)
    return boto3.client(_AGENTCORE_CONTROL_SERVICE, region_name=region, **creds)


def _iam_client(ai_service):
    import boto3
    creds, region = _boto_creds(ai_service)
    # IAM is global — region is still required for the STS endpoint
    return boto3.client("iam", region_name=region, **creds)


# ---------------------------------------------------------------------------
# IAM auto-role helpers
# ---------------------------------------------------------------------------

def _auto_role_name(agent_id: int) -> str:
    return f"{_AUTO_ROLE_PREFIX}{agent_id}"


def _get_or_create_execution_role(iam, agent_id: int) -> str:
    """Return the ARN of the auto-managed AgentCore execution role.

    Creates the role (with trust policy + inline permissions) on first call.
    Always refreshes the inline policy so permission changes take effect on re-deploy.
    """
    role_name = _auto_role_name(agent_id)

    # Inline policy — defined first so we can always apply it (create or update)
    inline_policy = json.dumps({
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": ["bedrock-agentcore:*"],
                "Resource": "*"
            },
            {
                "Effect": "Allow",
                "Action": [
                    "ecr:GetAuthorizationToken",
                    "ecr:BatchGetImage",
                    "ecr:GetDownloadUrlForLayer",
                ],
                "Resource": "*"
            },
            {
                "Effect": "Allow",
                "Action": ["s3:GetObject"],
                "Resource": "arn:aws:s3:::*/*"
            }
        ]
    })

    # Check if role already exists
    role_existed = False
    try:
        resp = iam.get_role(RoleName=role_name)
        role_arn = resp["Role"]["Arn"]
        role_existed = True
        logger.info("IAM role %s already exists: %s — refreshing inline policy", role_name, role_arn)
    except iam.exceptions.NoSuchEntityException:
        # Trust policy — allows AgentCore to assume this role
        trust_policy = json.dumps({
            "Version": "2012-10-17",
            "Statement": [{
                "Effect": "Allow",
                "Principal": {"Service": "bedrock-agentcore.amazonaws.com"},
                "Action": "sts:AssumeRole"
            }]
        })

        resp = iam.create_role(
            RoleName=role_name,
            AssumeRolePolicyDocument=trust_policy,
            Description=f"Auto-created by Mattin AI for AgentCore Runtime agent {agent_id}",
            Tags=[{"Key": "ManagedBy", "Value": "Mattin"}, {"Key": "AgentId", "Value": str(agent_id)}],
        )
        role_arn = resp["Role"]["Arn"]
        logger.info("Created IAM role %s (%s) for AgentCore agent %s", role_name, role_arn, agent_id)

    # Always refresh the inline policy (idempotent — create or replace)
    iam.put_role_policy(
        RoleName=role_name,
        PolicyName=_AUTO_POLICY_NAME,
        PolicyDocument=inline_policy,
    )

    if not role_existed:
        # IAM propagation — wait before using a brand-new role in CreateAgentRuntime.
        # Global IAM propagation can take up to 60 s; 30 s covers most cases.
        time.sleep(30)

    return role_arn


def _try_delete_auto_role(iam, agent_id: int) -> None:
    """Delete the auto-managed role if it exists. Best-effort."""
    role_name = _auto_role_name(agent_id)
    try:
        iam.delete_role_policy(RoleName=role_name, PolicyName=_AUTO_POLICY_NAME)
    except Exception:
        pass
    try:
        iam.delete_role(RoleName=role_name)
        logger.info("Deleted auto IAM role %s", role_name)
    except Exception as exc:
        logger.debug("Could not delete auto IAM role %s: %s", role_name, exc)


# ---------------------------------------------------------------------------
# Deployment helpers
# ---------------------------------------------------------------------------

def _build_spec(agent) -> Dict[str, Any]:
    description = (agent.description or agent.name or "").strip()
    if not description:
        description = f"mattin agent {agent.agent_id}"

    s3_uri = getattr(agent, "agentcore_s3_code_uri", None)
    container_uri = getattr(agent, "agentcore_container_uri", None)

    if s3_uri:
        # S3 code artifact — codeConfiguration
        runtime = getattr(agent, "agentcore_s3_runtime", None) or "PYTHON_3_12"
        entry_point = getattr(agent, "agentcore_s3_entry_point", None) or "agent.py"

        # Parse s3://bucket/prefix/key.zip → bucket + prefix
        s3_path = s3_uri.removeprefix("s3://")
        s3_bucket, _, s3_prefix = s3_path.partition("/")

        artifact = {
            "codeConfiguration": {
                "runtime": runtime,
                "entryPoint": [entry_point],   # must be a list
                "code": {
                    "s3": {
                        "bucket": s3_bucket,
                        "prefix": s3_prefix,
                    }
                },
            }
        }
    else:
        # ECR container image
        artifact = {
            "containerConfiguration": {
                "containerUri": container_uri,
            }
        }

    return {
        "agentRuntimeName": f"mattin_agent_{agent.agent_id}",
        "description": description[:200],
        "agentRuntimeArtifact": artifact,
        "roleArn": agent.agentcore_role_arn,
        "networkConfiguration": {"networkMode": "PUBLIC"},
    }


def _register_sync(db: Session, agent) -> None:
    from repositories.agent_repository import AgentRepository

    if not getattr(agent, "agentcore_s3_code_uri", None) and not getattr(agent, "agentcore_container_uri", None):
        raise ValueError(
            "Either agentcore_s3_code_uri (S3 code zip) or agentcore_container_uri (ECR image) "
            "is required. Set one in the Runtime tab and save the agent first."
        )

    # Auto-create IAM execution role if the user did not provide one
    if not getattr(agent, "agentcore_role_arn", None):
        logger.info("No role ARN set for agent %s — creating one automatically.", agent.agent_id)
        iam = _iam_client(agent.ai_service)
        agent.agentcore_role_arn = _get_or_create_execution_role(iam, agent.agent_id)
        AgentRepository.update(db, agent)

    client = _agentcore_client(agent.ai_service)
    spec = _build_spec(agent)

    agent.deployment_status = "deploying"
    agent.deployment_error = None
    AgentRepository.update(db, agent)

    try:
        if agent.agentcore_runtime_id:
            # UpdateAgentRuntime does not accept agentRuntimeName
            update_spec = {k: v for k, v in spec.items() if k != "agentRuntimeName"}
            try:
                resp = client.update_agent_runtime(
                    agentRuntimeId=agent.agentcore_runtime_id, **update_spec
                )
            except client.exceptions.ResourceNotFoundException:
                # Runtime was deleted on AWS side — reset and recreate
                logger.warning(
                    "AgentRuntime %s not found on AWS — resetting and creating a new one.",
                    agent.agentcore_runtime_id,
                )
                agent.agentcore_runtime_id = None
                agent.agentcore_runtime_arn = None
                resp = client.create_agent_runtime(**spec)
        else:
            resp = client.create_agent_runtime(**spec)

        # The response may wrap the runtime object under "agentRuntime" or
        # expose fields at the top level — handle both shapes.
        aws_agent = resp.get("agentRuntime") or resp
        saved_id = aws_agent.get("agentRuntimeId")
        saved_arn = aws_agent.get("agentRuntimeArn")
        aws_status = aws_agent.get("status") or aws_agent.get("agentRuntimeStatus") or "CREATING"
        if saved_id:
            agent.agentcore_runtime_id = saved_id
        elif not agent.agentcore_runtime_id:
            logger.warning("CreateAgentRuntime response had no agentRuntimeId. Full response: %s", resp)
        if saved_arn:
            agent.agentcore_runtime_arn = saved_arn
        elif not getattr(agent, "agentcore_runtime_arn", None):
            logger.warning("CreateAgentRuntime response had no agentRuntimeArn. Full response: %s", resp)

        # Poll until READY / FAILED (max 5 min, every 10 s)
        _TERMINAL_STATUSES = {"READY", "FAILED", "DELETING", "DELETED"}
        _POLL_INTERVAL = 10
        _POLL_TIMEOUT = 300
        elapsed = 0
        runtime_id_for_poll = agent.agentcore_runtime_id
        if aws_status not in _TERMINAL_STATUSES and runtime_id_for_poll:
            logger.info("AgentCore runtime %s is %s — polling for READY …", runtime_id_for_poll, aws_status)
            while elapsed < _POLL_TIMEOUT:
                time.sleep(_POLL_INTERVAL)
                elapsed += _POLL_INTERVAL
                try:
                    poll_resp = client.get_agent_runtime(agentRuntimeId=runtime_id_for_poll)
                    poll_agent = poll_resp.get("agentRuntime") or poll_resp
                    aws_status = poll_agent.get("status") or poll_agent.get("agentRuntimeStatus") or aws_status
                    logger.info("AgentCore runtime %s status: %s (%ds elapsed)", runtime_id_for_poll, aws_status, elapsed)
                    if aws_status in _TERMINAL_STATUSES:
                        break
                except Exception as poll_exc:
                    logger.warning("Poll GetAgentRuntime failed: %s", poll_exc)
                    break
            else:
                logger.warning("AgentCore runtime %s did not reach READY within %ds", runtime_id_for_poll, _POLL_TIMEOUT)
        agent.deployment_status = "deployed"
        agent.deployment_error = None
        agent.deployment_updated_at = datetime.now(timezone.utc)
        AgentRepository.update(db, agent)

        logger.info(
            "AgentCore deploy OK agent_id=%s runtime_id=%s aws_status=%s role=%s",
            agent.agent_id, agent.agentcore_runtime_id, aws_status, agent.agentcore_role_arn,
        )
        return aws_status

    except Exception as exc:
        agent.deployment_status = "failed"
        agent.deployment_error = str(exc)[:2000]
        agent.deployment_updated_at = datetime.now(timezone.utc)
        AgentRepository.update(db, agent)
        logger.error("AgentCore deploy FAILED agent_id=%s: %s", agent.agent_id, exc)
        raise


# ---------------------------------------------------------------------------
# Service class
# ---------------------------------------------------------------------------

class AgentCoreService:

    async def deploy(self, db: Session, agent) -> Dict[str, Any]:
        """Create or update the AgentCore Runtime for this agent.

        Auto-creates the IAM execution role if agentcore_role_arn is not set.
        """
        aws_status = await asyncio.to_thread(_register_sync, db, agent)
        result = self.get_status(agent)
        # Override aws_status with the value from the create/update response
        # (avoids a second GetAgentRuntime call and works even if agent is detached)
        if aws_status:
            result["aws_status"] = aws_status
        return result

    def get_status(self, agent) -> Dict[str, Any]:
        """Return local + live AWS status."""
        runtime_id = getattr(agent, "agentcore_runtime_id", None)
        aws_status: Optional[str] = None

        if runtime_id:
            try:
                client = _agentcore_client(agent.ai_service)
                resp = client.get_agent_runtime(agentRuntimeId=runtime_id)
                aws_status = resp.get("agentRuntime", {}).get("status")
            except Exception as exc:
                logger.warning("get_status AWS call failed agent_id=%s: %s", agent.agent_id, exc)
                aws_status = "UNREACHABLE"

        return {
            "agent_id": agent.agent_id,
            "runtime_backend": getattr(agent, "runtime_backend", "local"),
            "deployment_status": getattr(agent, "deployment_status", "not_deployed"),
            "agentcore_runtime_id": runtime_id,
            "agentcore_role_arn": getattr(agent, "agentcore_role_arn", None),
            "aws_status": aws_status,
            "deployment_updated_at": (
                agent.deployment_updated_at.isoformat()
                if getattr(agent, "deployment_updated_at", None) else None
            ),
            "deployment_error": getattr(agent, "deployment_error", None),
        }

    def delete_remote(self, agent) -> None:
        """De-register from AgentCore Runtime and clean up auto-created IAM role."""
        runtime_id = getattr(agent, "agentcore_runtime_id", None)
        if runtime_id:
            try:
                client = _agentcore_client(agent.ai_service)
                client.delete_agent_runtime(agentRuntimeId=runtime_id)
                logger.info("AgentCore runtime %s deleted (agent_id=%s)", runtime_id, agent.agent_id)
            except Exception as exc:
                logger.warning(
                    "AgentCore delete_remote failed agent_id=%s: %s", agent.agent_id, exc
                )

        # Clean up the auto-created IAM role (only the Mattin-managed one)
        role_arn = getattr(agent, "agentcore_role_arn", None) or ""
        if _AUTO_ROLE_PREFIX in role_arn:
            try:
                iam = _iam_client(agent.ai_service)
                _try_delete_auto_role(iam, agent.agent_id)
            except Exception as exc:
                logger.debug("IAM role cleanup failed agent_id=%s: %s", agent.agent_id, exc)
