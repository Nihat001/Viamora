from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class PreferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    budget_min: Decimal | None = None
    budget_max: Decimal | None = None
    interests: str | None = None
    travel_style: str | None = None
    preferred_place_type: str | None = None
    transport_preference: str | None = None
    food_preference: str | None = None
