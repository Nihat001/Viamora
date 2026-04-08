from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class AccommodationBase(BaseModel):
    external_accommodation_id: str
    name: str
    address: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    rating: Decimal | None = None
    estimated_price_total: Decimal | None = None
    price_currency: str | None = None
    price_label: str | None = None
    amenity_summary: list[str] = Field(default_factory=list)
    provider: str
    budget_fit_label: str | None = None
    location_fit_label: str | None = None
    stay_tags: list[str] = Field(default_factory=list)
    comparison_score: Decimal | None = None
    comparison_summary: str | None = None


class AccommodationSearchResult(AccommodationBase):
    pass


class AccommodationDetailsResponse(AccommodationBase):
    details_summary: str | None = None
    stay_nights: int | None = None
    check_in_date: date | None = None
    check_out_date: date | None = None


class SelectedAccommodationResponse(AccommodationBase):
    model_config = ConfigDict(from_attributes=True)


class TripAccommodationSelectionRequest(BaseModel):
    accommodation_id: str = Field(min_length=3, max_length=255)
