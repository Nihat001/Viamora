from decimal import Decimal

from pydantic import BaseModel, Field


class PlaceSearchResult(BaseModel):
    external_place_id: str
    name: str
    formatted_address: str | None = None
    types: list[str] = Field(default_factory=list)
    primary_type: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    rating: Decimal | None = None


class PlaceDetailsResponse(PlaceSearchResult):
    google_maps_uri: str | None = None
    website_uri: str | None = None
    editorial_summary: str | None = None
    opening_info: list[str] = Field(default_factory=list)


class AttachPlaceRequest(BaseModel):
    external_place_id: str
