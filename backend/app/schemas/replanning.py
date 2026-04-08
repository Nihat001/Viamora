from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.trip import TripResponse


class ReplanningConflictResponse(BaseModel):
    id: str
    conflict_type: str
    severity: str
    day_number: int | None = None
    day_date: str | None = None
    affected_item_ids: list[UUID] = Field(default_factory=list)
    reason_code: str
    summary: str


class ReplanningScoreBreakdown(BaseModel):
    resolution_gain: Decimal = Decimal("0")
    weather_improvement: Decimal = Decimal("0")
    schedule_recovery: Decimal = Decimal("0")
    route_improvement: Decimal = Decimal("0")
    budget_improvement: Decimal = Decimal("0")
    recommendation_fit: Decimal = Decimal("0")
    total: Decimal = Decimal("0")


class ReplanningSuggestionResponse(BaseModel):
    id: str
    conflict_id: str
    action_type: str
    target_day_number: int | None = None
    affected_item_ids: list[UUID] = Field(default_factory=list)
    score: Decimal
    proposal_summary: str
    explanation_text: str
    score_breakdown: ReplanningScoreBreakdown
    replacement_place_id: str | None = None
    replacement_place_name: str | None = None
    replacement_place_type: str | None = None
    replacement_place_address: str | None = None


class ReplanningPreviewResponse(BaseModel):
    trip_id: UUID
    generated_at: datetime
    notes: list[str] = Field(default_factory=list)
    conflicts: list[ReplanningConflictResponse] = Field(default_factory=list)
    suggestions: list[ReplanningSuggestionResponse] = Field(default_factory=list)


class ReplanningApplyRequest(BaseModel):
    suggestion_id: str


class ReplanningApplyResponse(BaseModel):
    applied_suggestion_id: str
    message: str
    trip: TripResponse
