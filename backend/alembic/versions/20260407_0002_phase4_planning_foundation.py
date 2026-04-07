"""phase4 planning foundation

Revision ID: 20260407_0002
Revises: 20260405_0001
Create Date: 2026-04-07 11:00:00
"""

from collections.abc import Sequence
from typing import Union

from alembic import op
import sqlalchemy as sa

revision: str = "20260407_0002"
down_revision: Union[str, None] = "20260405_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("user_preferences", sa.Column("pace", sa.String(length=100), nullable=True))
    op.add_column(
        "user_preferences",
        sa.Column("indoor_outdoor_preference", sa.String(length=100), nullable=True),
    )

    op.add_column("itinerary_items", sa.Column("place_name", sa.String(length=255), nullable=True))
    op.add_column(
        "itinerary_items",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index(
        op.f("ix_itinerary_items_trip_day_id"),
        "itinerary_items",
        ["trip_day_id"],
        unique=False,
    )

    op.execute("UPDATE itinerary_items SET place_name = title WHERE place_name IS NULL")
    op.execute("DELETE FROM itinerary_items WHERE trip_day_id IS NULL")
    op.alter_column("itinerary_items", "place_name", nullable=False)
    op.drop_constraint("itinerary_items_trip_day_id_fkey", "itinerary_items", type_="foreignkey")
    op.alter_column("itinerary_items", "trip_day_id", nullable=False)
    op.create_foreign_key(
        "itinerary_items_trip_day_id_fkey",
        "itinerary_items",
        "trip_days",
        ["trip_day_id"],
        ["id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint("itinerary_items_trip_day_id_fkey", "itinerary_items", type_="foreignkey")
    op.create_foreign_key(
        "itinerary_items_trip_day_id_fkey",
        "itinerary_items",
        "trip_days",
        ["trip_day_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.alter_column("itinerary_items", "trip_day_id", nullable=True)
    op.drop_index(op.f("ix_itinerary_items_trip_day_id"), table_name="itinerary_items")
    op.drop_column("itinerary_items", "updated_at")
    op.drop_column("itinerary_items", "place_name")
    op.drop_column("user_preferences", "indoor_outdoor_preference")
    op.drop_column("user_preferences", "pace")
