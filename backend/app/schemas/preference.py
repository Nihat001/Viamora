from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PreferenceUpdate(BaseModel):
    budget_min: Decimal | None = Field(default=None, ge=0)
    budget_max: Decimal | None = Field(default=None, ge=0)
    interests: str | None = None
    travel_style: str | None = Field(default=None, max_length=100)
    pace: str | None = Field(default=None, max_length=100)
    transport_preference: str | None = Field(default=None, max_length=100)
    food_preference: str | None = Field(default=None, max_length=100)
    indoor_outdoor_preference: str | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def validate_budget_range(self):
        if (
            self.budget_min is not None
            and self.budget_max is not None
            and self.budget_max < self.budget_min
        ):
            raise ValueError("budget_max must be greater than or equal to budget_min")
        return self


class PreferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    budget_min: Decimal | None = None
    budget_max: Decimal | None = None
    interests: str | None = None
    travel_style: str | None = None
    pace: str | None = None
    transport_preference: str | None = None
    food_preference: str | None = None
    indoor_outdoor_preference: str | None = None
    created_at: datetime
    updated_at: datetime
