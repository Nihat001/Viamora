"""phase10 accommodation integration

Revision ID: 20260408_0004
Revises: 20260407_0003
Create Date: 2026-04-08 13:10:00
"""

from collections.abc import Sequence
from typing import Union

from alembic import op
import sqlalchemy as sa

revision: str = "20260408_0004"
down_revision: Union[str, None] = "20260407_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("trips", sa.Column("accommodation_external_id", sa.String(length=255), nullable=True))
    op.add_column("trips", sa.Column("accommodation_name", sa.String(length=255), nullable=True))
    op.add_column("trips", sa.Column("accommodation_address", sa.String(length=500), nullable=True))
    op.add_column("trips", sa.Column("accommodation_latitude", sa.Numeric(9, 6), nullable=True))
    op.add_column("trips", sa.Column("accommodation_longitude", sa.Numeric(9, 6), nullable=True))
    op.add_column("trips", sa.Column("accommodation_rating", sa.Numeric(3, 2), nullable=True))
    op.add_column("trips", sa.Column("accommodation_price_total", sa.Numeric(10, 2), nullable=True))
    op.add_column("trips", sa.Column("accommodation_price_currency", sa.String(length=10), nullable=True))
    op.add_column("trips", sa.Column("accommodation_provider", sa.String(length=50), nullable=True))
    op.add_column("trips", sa.Column("accommodation_amenities", sa.JSON(), nullable=True))
    op.add_column("trips", sa.Column("accommodation_summary", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("trips", "accommodation_summary")
    op.drop_column("trips", "accommodation_amenities")
    op.drop_column("trips", "accommodation_provider")
    op.drop_column("trips", "accommodation_price_currency")
    op.drop_column("trips", "accommodation_price_total")
    op.drop_column("trips", "accommodation_rating")
    op.drop_column("trips", "accommodation_longitude")
    op.drop_column("trips", "accommodation_latitude")
    op.drop_column("trips", "accommodation_address")
    op.drop_column("trips", "accommodation_name")
    op.drop_column("trips", "accommodation_external_id")
