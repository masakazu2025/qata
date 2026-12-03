"""位置の表の版と UI 要素の表を作る（要件 0012）

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-04
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "position_table_versions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("configuration", sa.String(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("screen_state_count", sa.Integer(), nullable=False),
        sa.Column("element_count", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("configuration", "version"),
    )
    op.create_table(
        "position_table_elements",
        sa.Column("version_id", sa.Integer(), nullable=False),
        sa.Column("screen_state", sa.String(), nullable=False),
        sa.Column("element", sa.String(), nullable=False),
        sa.Column("x", sa.String(), nullable=True),
        sa.Column("y", sa.String(), nullable=True),
        sa.Column("key", sa.String(), nullable=True),
        sa.ForeignKeyConstraint(["version_id"], ["position_table_versions.id"]),
        sa.PrimaryKeyConstraint("version_id", "screen_state", "element"),
    )


def downgrade() -> None:
    op.drop_table("position_table_elements")
    op.drop_table("position_table_versions")
