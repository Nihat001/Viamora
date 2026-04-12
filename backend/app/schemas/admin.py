from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.chat import ChatMessageResponse
from app.schemas.preference import PreferenceResponse


class AdminOverviewResponse(BaseModel):
    user_count: int
    admin_user_count: int
    trip_count: int
    itinerary_item_count: int
    chat_session_count: int
    accommodation_attached_trip_count: int


class AdminUserUpdate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=255)
    is_admin: bool


class AdminUserListItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    full_name: str
    is_admin: bool
    created_at: datetime
    trip_count: int = 0
    chat_session_count: int = 0
    preference: PreferenceResponse | None = None


class AdminTripListItemResponse(BaseModel):
    id: UUID
    user_id: UUID
    user_email: EmailStr
    user_full_name: str
    title: str
    destination_city: str
    start_date: date
    end_date: date
    total_budget: Decimal | None = None
    status: str
    trip_day_count: int = 0
    itinerary_item_count: int = 0
    chat_session_count: int = 0
    selected_accommodation_name: str | None = None
    created_at: datetime
    updated_at: datetime


class AdminItineraryItemListItemResponse(BaseModel):
    id: UUID
    trip_id: UUID
    trip_day_id: UUID
    user_id: UUID
    user_email: EmailStr
    trip_title: str
    day_number: int
    day_date: date
    title: str
    place_name: str
    item_type: str | None = None
    start_time: time | None = None
    end_time: time | None = None
    estimated_cost: Decimal | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class AdminChatSessionListItemResponse(BaseModel):
    id: UUID
    user_id: UUID
    user_email: EmailStr
    user_full_name: str
    trip_id: UUID | None = None
    trip_title: str | None = None
    message_count: int = 0
    last_message_preview: str | None = None
    created_at: datetime
    updated_at: datetime


class AdminChatSessionDetailResponse(BaseModel):
    id: UUID
    user_id: UUID
    user_email: EmailStr
    user_full_name: str
    trip_id: UUID | None = None
    trip_title: str | None = None
    created_at: datetime
    updated_at: datetime
    messages: list[ChatMessageResponse] = Field(default_factory=list)
