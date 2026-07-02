"""add_unique_constraint_users_email

Revision ID: 288cfe3d5a93
Revises: merge001_userdel_platform_role
Create Date: 2026-07-02 15:18:53.906477

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '288cfe3d5a93'
down_revision = 'merge001_userdel_platform_role'
branch_labels = None
depends_on = None


def upgrade():
    # Delete any duplicate rows (keeping the lowest user_id) before adding the
    # unique constraint so the migration is safe even if duplicates already exist.
    op.execute("""
        DELETE FROM "User"
        WHERE user_id NOT IN (
            SELECT MIN(user_id) FROM "User" GROUP BY email
        )
    """)
    op.alter_column('User', 'email',
               existing_type=sa.VARCHAR(length=255),
               nullable=False)
    op.create_unique_constraint('uq_user_email', 'User', ['email'])


def downgrade():
    op.drop_constraint('uq_user_email', 'User', type_='unique')
    op.alter_column('User', 'email',
               existing_type=sa.VARCHAR(length=255),
               nullable=True)
