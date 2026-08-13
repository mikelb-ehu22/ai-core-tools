"""Add bedrock_kb_id column to Silo table.

Enables silos of type BEDROCK_KB to reference an existing AWS Bedrock
Knowledge Base by its ID.  Credentials for the Bedrock Retrieve API are
stored in the silo's linked EmbeddingService (provider=Bedrock).

Revision ID: bedrock_kb001
Revises: agentcore004
Create Date: 2026-07-24
"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = 'bedrock_kb001'
down_revision = 'agentcore004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'Silo',
        sa.Column('bedrock_kb_id', sa.String(255), nullable=True),
    )


def downgrade() -> None:
    op.drop_column('Silo', 'bedrock_kb_id')
