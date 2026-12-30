"""Several cookie sessions per connector, used in turn; app_settings for the session limit.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-30 02:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "connector_sessions",
        sa.Column("label", sa.String(length=80), server_default="", nullable=False),
    )
    op.add_column(
        "connector_sessions",
        sa.Column("status", sa.String(length=20), server_default="active", nullable=False),
    )
    op.add_column(
        "connector_sessions", sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "connector_sessions",
        sa.Column("use_count", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column("connector_sessions", sa.Column("last_error", sa.Text(), nullable=True))
    # The single session each connector had becomes "Session 1".
    op.execute("UPDATE connector_sessions SET label = 'Session 1'")
    op.create_table(
        "app_settings",
        sa.Column("key", sa.String(length=100), nullable=False),
        sa.Column("value", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("key"),
    )


def downgrade() -> None:
    op.drop_table("app_settings")
    # Only one session per connector existed before: keep the most recently updated one.
    op.execute(
        "DELETE FROM connector_sessions a USING connector_sessions b "
        "WHERE a.connector_id = b.connector_id "
        "AND (a.updated_at, a.id) < (b.updated_at, b.id)"
    )
    for column in ("last_error", "use_count", "last_used_at", "status", "label"):
        op.drop_column("connector_sessions", column)
