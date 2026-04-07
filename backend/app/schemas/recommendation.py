from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class RecommendationScoreBreakdown(BaseModel):
    interest_match: Decimal = Decimal("0")
    budget_fit: Decimal = Decimal("0")
    weather_fit: Decimal = Decimal("0")
    proximity_fit: Decimal = Decimal("0")
    time_fit: Decimal = Decimal("0")
    category_fit: Decimal = Decimal("0")
    total: Decimal = Decimal("0")


class RecommendationResult(BaseModel):
    external_place_id: str
    name: str
    formatted_address: str | None = None
    types: list[str] = Field(default_factory=list)
    primary_type: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    rating: Decimal | None = None
    score: Decimal
    explanation_text: str
    score_breakdown: RecommendationScoreBreakdown
    budget_fit_label: str | None = None
    weather_fit_label: str | None = None
    proximity_label: str | None = None
    schedule_fit_label: str | None = None
    estimated_cost_hint: Decimal | None = None
    target_day_number: int | None = None
    target_day_date: str | None = None
    google_maps_uri: str | None = None


class RecommendationListResponse(BaseModel):
    trip_id: UUID
    destination_city: str
    generated_at: datetime
    target_day_number: int | None = None
    target_day_date: str | None = None
    notes: list[str] = Field(default_factory=list)
    recommendations: list[RecommendationResult] = Field(default_factory=list)
