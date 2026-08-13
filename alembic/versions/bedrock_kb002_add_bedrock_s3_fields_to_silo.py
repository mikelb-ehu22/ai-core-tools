"""add bedrock s3 and datasource fields to silo

Revision ID: bedrock_kb002
Revises: bedrock_kb001
Create Date: 2025-07-17

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'bedrock_kb002'
down_revision = 'bedrock_kb001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('Silo', sa.Column('bedrock_s3_bucket', sa.String(255), nullable=True))
    op.add_column('Silo', sa.Column('bedrock_s3_prefix', sa.String(500), nullable=True))
    op.add_column('Silo', sa.Column('bedrock_datasource_id', sa.String(255), nullable=True))


def downgrade() -> None:
    op.drop_column('Silo', 'bedrock_datasource_id')
    op.drop_column('Silo', 'bedrock_s3_prefix')
    op.drop_column('Silo', 'bedrock_s3_bucket')
