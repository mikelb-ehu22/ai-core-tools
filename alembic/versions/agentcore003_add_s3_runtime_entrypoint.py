"""Add agentcore_s3_runtime and agentcore_s3_entry_point to Agent table

Required by codeConfiguration: runtime (e.g. PYTHON_3_12) and
entryPoint (Python module, e.g. "agent").

Revision ID: agentcore003
Revises: agentcore002
Create Date: 2026-07-17 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

revision = 'agentcore003'
down_revision = 'agentcore002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('Agent', sa.Column('agentcore_s3_runtime', sa.String(64), nullable=True))
    op.add_column('Agent', sa.Column('agentcore_s3_entry_point', sa.String(256), nullable=True))


def downgrade() -> None:
    op.drop_column('Agent', 'agentcore_s3_entry_point')
    op.drop_column('Agent', 'agentcore_s3_runtime')
