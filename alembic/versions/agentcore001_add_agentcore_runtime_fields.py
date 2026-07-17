"""Add AgentCore Runtime fields to Agent table

Adds seven columns to support Amazon Bedrock AgentCore Runtime:
 - runtime_backend: 'local' (default) or 'agentcore'
 - agentcore_runtime_id: ID returned by CreateAgentRuntime after deploy
 - agentcore_role_arn: IAM execution role for the runtime container
 - agentcore_container_uri: ECR image URI of the agent container
 - deployment_status: lifecycle state (not_deployed / deploying / deployed / failed)
 - deployment_error: last error message from AWS
 - deployment_updated_at: timestamp of last deploy attempt

Revision ID: agentcore001
Revises: de844e7a0fdb
Create Date: 2026-07-17 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

revision = 'agentcore001'
down_revision = 'de844e7a0fdb'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('Agent', sa.Column(
        'runtime_backend', sa.String(32), nullable=False, server_default='local'))
    op.add_column('Agent', sa.Column(
        'agentcore_runtime_id', sa.String(256), nullable=True))
    op.add_column('Agent', sa.Column(
        'agentcore_role_arn', sa.String(512), nullable=True))
    op.add_column('Agent', sa.Column(
        'agentcore_container_uri', sa.String(512), nullable=True))
    op.add_column('Agent', sa.Column(
        'deployment_status', sa.String(32), nullable=False, server_default='not_deployed'))
    op.add_column('Agent', sa.Column(
        'deployment_error', sa.Text(), nullable=True))
    op.add_column('Agent', sa.Column(
        'deployment_updated_at', sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column('Agent', 'deployment_updated_at')
    op.drop_column('Agent', 'deployment_error')
    op.drop_column('Agent', 'deployment_status')
    op.drop_column('Agent', 'agentcore_container_uri')
    op.drop_column('Agent', 'agentcore_role_arn')
    op.drop_column('Agent', 'agentcore_runtime_id')
    op.drop_column('Agent', 'runtime_backend')
