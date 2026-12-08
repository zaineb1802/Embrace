"""child profile: gender (how stories and Arabic replies refer to the child)

Revision ID: 0002_child_gender
Revises: 0001_initial
Create Date: 2026-12-08
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_child_gender"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("child_profiles") as b:
        b.add_column(sa.Column("gender", sa.String(12), nullable=False, server_default="unspecified"))


def downgrade() -> None:
    with op.batch_alter_table("child_profiles") as b:
        b.drop_column("gender")
