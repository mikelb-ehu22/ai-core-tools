"""Amazon Bedrock AgentCore Runtime executor.

Invokes a deployed AgentCore Runtime via InvokeAgentRuntime.
Only used when agent.runtime_backend == 'agentcore'.

Credentials are resolved from the agent's AIService using the existing
resolve_bedrock_credentials() helper (Strategy A — static keys, no Cognito).
"""
from __future__ import annotations

import asyncio
import json
from typing import Any, Dict, Optional

from tools.aws_bedrock_utils import resolve_bedrock_credentials, DEFAULT_BEDROCK_REGION
from utils.logger import get_logger

logger = get_logger(__name__)

_AGENTCORE_RUNTIME_SERVICE = "bedrock-agentcore"


def _invoke_sync(
    agentcore_runtime_arn: str,
    message: str,
    session_id: str,
    creds: Dict[str, Any],
    region: str,
) -> str:
    """Blocking boto3 call — executed in a thread to avoid blocking the event loop."""
    import boto3

    client = boto3.client(_AGENTCORE_RUNTIME_SERVICE, region_name=region, **creds)

    payload = json.dumps({"message": message})

    # runtimeSessionId must be ≥ 33 characters — pad with a fixed suffix if needed
    if len(session_id) < 33:
        session_id = session_id + "-" + ("0" * (33 - len(session_id) - 1))

    response = client.invoke_agent_runtime(
        agentRuntimeArn=agentcore_runtime_arn,
        payload=payload,
        runtimeSessionId=session_id,
    )

    # Response payload may be a stream or a direct bytes body
    raw = response.get("response", b"")
    if hasattr(raw, "read"):
        raw = raw.read()
    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode("utf-8", errors="replace")

    # Attempt to unwrap {"message": "..."} envelope if the container returns one
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return str(parsed.get("message") or parsed.get("output") or parsed.get("text") or raw)
    except (json.JSONDecodeError, ValueError):
        pass

    return raw


async def invoke_agentcore_runtime(
    agent,
    message: str,
    session_id: str,
    user_context: Optional[Dict] = None,
) -> str:
    """Invoke a deployed AgentCore Runtime and return the response text."""
    agentcore_runtime_arn = getattr(agent, "agentcore_runtime_arn", None)
    if not agentcore_runtime_arn:
        raise RuntimeError(
            f"Agent {agent.agent_id} has runtime_backend='agentcore' but no "
            "agentcore_runtime_arn — re-deploy the runtime to populate this field."
        )

    ai_service = agent.ai_service
    creds = resolve_bedrock_credentials(ai_service)
    region = creds.pop("region_name", DEFAULT_BEDROCK_REGION)

    logger.info(
        "agentcore_runtime: invoking agent_id=%s runtime_arn=%s session=%s",
        agent.agent_id, agentcore_runtime_arn, session_id,
    )

    return await asyncio.to_thread(
        _invoke_sync, agentcore_runtime_arn, message, session_id, creds, region
    )
