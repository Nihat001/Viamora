from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class DayWeatherSummaryResponse(BaseModel):
    date: date
    forecast_available: bool = False
    weather_summary: str | None = None
    temperature_celsius: Decimal | None = None
    min_temperature_celsius: Decimal | None = None
    max_temperature_celsius: Decimal | None = None
    precipitation_probability: Decimal | None = None
    rain_expected: bool = False
    suitability_label: str | None = None
    warning_text: str | None = None


class ItemWeatherContextResponse(BaseModel):
    forecast_time: datetime | None = None
    weather_summary: str | None = None
    temperature_celsius: Decimal | None = None
    suitability_label: str | None = None
    warning_text: str | None = None
    weather_sensitive: bool = False


class TripWeatherResponse(BaseModel):
    trip_id: UUID
    destination_city: str
    location_name: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    forecast_source: str = Field(default="openweather")
    coverage_note: str | None = None
    day_summaries: list[DayWeatherSummaryResponse] = Field(default_factory=list)
