import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Trip(Base):
    __tablename__ = "trips"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    destination_city: Mapped[str] = mapped_column(String(255), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    total_budget: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    notes: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(50), default="draft", nullable=False)
    accommodation_external_id: Mapped[str | None] = mapped_column(String(255))
    accommodation_name: Mapped[str | None] = mapped_column(String(255))
    accommodation_address: Mapped[str | None] = mapped_column(String(500))
    accommodation_latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    accommodation_longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    accommodation_rating: Mapped[Decimal | None] = mapped_column(Numeric(3, 2))
    accommodation_price_total: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    accommodation_price_currency: Mapped[str | None] = mapped_column(String(10))
    accommodation_provider: Mapped[str | None] = mapped_column(String(50))
    accommodation_amenities: Mapped[list[str] | None] = mapped_column(JSON)
    accommodation_summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    user = relationship("User", back_populates="trips")
    trip_days = relationship(
        "TripDay",
        back_populates="trip",
        cascade="all, delete-orphan",
        order_by="TripDay.day_number",
    )
    itinerary_items = relationship(
        "ItineraryItem",
        back_populates="trip",
        cascade="all, delete-orphan",
        order_by="ItineraryItem.order_index",
    )
    chat_sessions = relationship("ChatSession", back_populates="trip", cascade="all, delete-orphan")
