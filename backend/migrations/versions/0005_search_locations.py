"""Several search areas per search: search_profiles.locations_json replaces location_json.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-29 07:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "search_profiles",
        sa.Column(
            "locations_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="[]",
            nullable=False,
        ),
    )
    op.execute(
        "UPDATE search_profiles SET locations_json = jsonb_build_array(location_json) "
        "WHERE location_json IS NOT NULL AND location_json <> 'null'::jsonb"
    )
    op.drop_column("search_profiles", "location_json")
    # Templates store the criteria as JSON: move "location" into "locations" too.
    op.execute(
        "UPDATE search_templates SET criteria = (criteria - 'location') || jsonb_build_object("
        "'locations', CASE WHEN jsonb_typeof(criteria -> 'location') = 'object' "
        "THEN jsonb_build_array(criteria -> 'location') ELSE '[]'::jsonb END) "
        "WHERE criteria ? 'location'"
    )


def downgrade() -> None:
    op.add_column(
        "search_profiles",
        sa.Column("location_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    # Only the first area survives a downgrade.
    op.execute(
        "UPDATE search_profiles SET location_json = locations_json -> 0 "
        "WHERE jsonb_array_length(locations_json) > 0"
    )
    op.drop_column("search_profiles", "locations_json")
    op.execute(
        "UPDATE search_templates SET criteria = (criteria - 'locations') || jsonb_build_object("
        "'location', COALESCE(criteria -> 'locations' -> 0, 'null'::jsonb)) "
        "WHERE criteria ? 'locations'"
    )
