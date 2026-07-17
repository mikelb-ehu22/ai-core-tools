"""Add agentcore_s3_code_uri to Agent table

Allows using S3-hosted code packages (codeConfiguration) as an alternative
to ECR container images (containerConfiguration) for AgentCore Runtime.

Revision ID: agentcore002
Revises: agentcore001
Create Date: 2026-07-17 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

revision = 'agentcore002'
down_revision = 'agentcore001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('Agent', sa.Column('agentcore_s3_code_uri', sa.String(512), nullable=True))


def downgrade() -> None:
    op.drop_column('Agent', 'agentcore_s3_code_uri')
