"""phase5 places integration

Revision ID: 20260407_0003
Revises: 20260407_0002
Create Date: 2026-04-07 17:30:00
"""

from collections.abc import Sequence
from typing import Union

from alembic import op
import sqlalchemy as sa

revision: str = "20260407_0003"
down_revision: Union[str, None] = "20260407_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "itinerary_items",
        sa.Column("external_place_id", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "itinerary_items",
        sa.Column("formatted_address", sa.String(length=500), nullable=True),
    )
    op.add_column(
        "itinerary_items",
        sa.Column("latitude", sa.Numeric(9, 6), nullable=True),
    )
    op.add_column(
        "itinerary_items",
        sa.Column("longitude", sa.Numeric(9, 6), nullable=True),
    )
    op.add_column(
        "itinerary_items",
        sa.Column("place_types", sa.JSON(), nullable=True),
    )
    op.add_column(
        "itinerary_items",
        sa.Column("primary_type", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "itinerary_items",
        sa.Column("place_rating", sa.Numeric(3, 2), nullable=True),
    )
    op.add_column(
        "itinerary_items",
        sa.Column("google_maps_uri", sa.String(length=500), nullable=True),
    )
    op.create_index(
        op.f("ix_itinerary_items_external_place_id"),
        "itinerary_items",
        ["external_place_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_itinerary_items_external_place_id"), table_name="itinerary_items")
    op.drop_column("itinerary_items", "google_maps_uri")
    op.drop_column("itinerary_items", "place_rating")
    op.drop_column("itinerary_items", "primary_type")
    op.drop_column("itinerary_items", "place_types")
    op.drop_column("itinerary_items", "longitude")
    op.drop_column("itinerary_items", "latitude")
    op.drop_column("itinerary_items", "formatted_address")
    op.drop_column("itinerary_items", "external_place_id")
