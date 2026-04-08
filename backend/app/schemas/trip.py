from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from app.schemas.accommodation import SelectedAccommodationResponse
from app.schemas.itinerary import ItineraryItemResponse
from app.schemas.weather import DayWeatherSummaryResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator


class TripBase(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    destination_city: str = Field(min_length=2, max_length=255)
    start_date: date
    end_date: date
    total_budget: Decimal | None = Field(default=None, ge=0)
    notes: str | None = None
    status: str = Field(default="draft", min_length=2, max_length=50)

    @field_validator("end_date")
    @classmethod
    def validate_dates(cls, end_date: date, info):
        start_date = info.data.get("start_date")
        if start_date and end_date < start_date:
            raise ValueError("end_date must be on or after start_date")
        return end_date


class TripCreate(TripBase):
    pass


class TripUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    destination_city: str | None = Field(default=None, min_length=2, max_length=255)
    start_date: date | None = None
    end_date: date | None = None
    total_budget: Decimal | None = Field(default=None, ge=0)
    notes: str | None = None
    status: str | None = Field(default=None, min_length=2, max_length=50)

    @field_validator("end_date")
    @classmethod
    def validate_dates(cls, end_date: date | None, info):
        start_date = info.data.get("start_date")
        if start_date and end_date and end_date < start_date:
            raise ValueError("end_date must be on or after start_date")
        return end_date


class RouteSegmentResponse(BaseModel):
    from_item_id: UUID
    to_item_id: UUID
    distance_meters: int | None = None
    duration_seconds: int | None = None
    travel_mode: str


class TripDayResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    trip_id: UUID
    day_number: int
    date: date
    estimated_cost: Decimal | None = None
    weather_summary: str | None = None
    weather: DayWeatherSummaryResponse | None = None
    estimated_total_cost: Decimal | None = None
    scheduled_duration_seconds: int = 0
    route_segments: list["RouteSegmentResponse"] = Field(default_factory=list)
    itinerary_items: list[ItineraryItemResponse] = Field(default_factory=list)


class TripResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    title: str
    destination_city: str
    start_date: date
    end_date: date
    total_budget: Decimal | None = None
    notes: str | None = None
    status: str
    estimated_total_cost: Decimal | None = None
    total_scheduled_duration_seconds: int = 0
    weather_coverage_note: str | None = None
    selected_accommodation: SelectedAccommodationResponse | None = None
    created_at: datetime
    updated_at: datetime
    trip_days: list[TripDayResponse] = Field(default_factory=list)


class TripSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    title: str
    destination_city: str
    start_date: date
    end_date: date
    total_budget: Decimal | None = None
    notes: str | None = None
    status: str
    created_at: datetime
    updated_at: datetime
