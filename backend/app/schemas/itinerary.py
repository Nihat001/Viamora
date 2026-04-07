from datetime import datetime, time
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.weather import ItemWeatherContextResponse


class ItineraryItemBase(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    place_name: str = Field(min_length=2, max_length=255)
    start_time: time | None = None
    end_time: time | None = None
    estimated_cost: Decimal | None = Field(default=None, ge=0)
    item_type: str | None = Field(default=None, max_length=100)
    notes: str | None = None

    @model_validator(mode="after")
    def validate_time_range(self):
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValueError("end_time must be later than start_time")
        return self


class ItineraryItemCreate(ItineraryItemBase):
    pass


class ItineraryItemUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    place_name: str | None = Field(default=None, min_length=2, max_length=255)
    start_time: time | None = None
    end_time: time | None = None
    estimated_cost: Decimal | None = Field(default=None, ge=0)
    item_type: str | None = Field(default=None, max_length=100)
    notes: str | None = None

    @model_validator(mode="after")
    def validate_time_range(self):
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValueError("end_time must be later than start_time")
        return self


class ItineraryItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    trip_id: UUID
    trip_day_id: UUID
    title: str
    place_name: str
    external_place_id: str | None = None
    formatted_address: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    place_types: list[str] | None = None
    primary_type: str | None = None
    place_rating: Decimal | None = None
    google_maps_uri: str | None = None
    item_type: str | None = None
    start_time: time | None = None
    end_time: time | None = None
    order_index: int
    estimated_cost: Decimal | None = None
    notes: str | None = None
    weather_context: ItemWeatherContextResponse | None = None
    created_at: datetime
    updated_at: datetime


class ItineraryReorderRequest(BaseModel):
    item_ids: list[UUID] = Field(min_length=1)
