"""Add agentcore_runtime_arn to Agent table

The InvokeAgentRuntime API requires agentRuntimeArn, not agentRuntimeId.
Store the ARN returned by CreateAgentRuntime for use at invocation time.

Revision ID: agentcore004
Revises: agentcore003
Create Date: 2026-07-17 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

revision = 'agentcore004'
down_revision = 'agentcore003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('Agent', sa.Column('agentcore_runtime_arn', sa.String(512), nullable=True))


def downgrade() -> None:
    op.drop_column('Agent', 'agentcore_runtime_arn')
