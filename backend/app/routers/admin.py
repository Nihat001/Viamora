from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_admin
from app.models.user import User
from app.schemas.admin import (
    AdminChatSessionDetailResponse,
    AdminChatSessionListItemResponse,
    AdminItineraryItemListItemResponse,
    AdminOverviewResponse,
    AdminTripListItemResponse,
    AdminUserListItemResponse,
    AdminUserUpdate,
)
from app.schemas.itinerary import ItineraryItemUpdate
from app.schemas.preference import PreferenceResponse, PreferenceUpdate
from app.schemas.trip import TripUpdate
from app.services.admin_service import (
    delete_admin_chat_session,
    delete_admin_itinerary_item,
    delete_admin_trip,
    delete_admin_user,
    get_admin_chat_session,
    get_admin_overview,
    list_admin_chat_sessions,
    list_admin_itinerary_items,
    list_admin_trips,
    list_admin_users,
    update_admin_itinerary_item,
    update_admin_trip,
    update_admin_user,
    update_admin_user_preference,
)

router = APIRouter(dependencies=[Depends(get_current_admin)])


@router.get("/overview", response_model=AdminOverviewResponse)
def get_admin_overview_endpoint(db: Session = Depends(get_db)) -> AdminOverviewResponse:
    return get_admin_overview(db)


@router.get("/users", response_model=list[AdminUserListItemResponse])
def list_admin_users_endpoint(
    q: str | None = Query(default=None, min_length=1),
    db: Session = Depends(get_db),
) -> list[AdminUserListItemResponse]:
    return list_admin_users(db, q=q)


@router.put("/users/{user_id}", response_model=AdminUserListItemResponse)
def update_admin_user_endpoint(
    user_id: UUID,
    payload: AdminUserUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
) -> AdminUserListItemResponse:
    return update_admin_user(db, current_admin, user_id, payload)


@router.put("/users/{user_id}/preferences", response_model=PreferenceResponse)
def update_admin_user_preference_endpoint(
    user_id: UUID,
    payload: PreferenceUpdate,
    db: Session = Depends(get_db),
) -> PreferenceResponse:
    return update_admin_user_preference(db, user_id, payload)


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_admin_user_endpoint(
    user_id: UUID,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
) -> None:
    delete_admin_user(db, current_admin, user_id)


@router.get("/trips", response_model=list[AdminTripListItemResponse])
def list_admin_trips_endpoint(
    q: str | None = Query(default=None, min_length=1),
    db: Session = Depends(get_db),
) -> list[AdminTripListItemResponse]:
    return list_admin_trips(db, q=q)


@router.put("/trips/{trip_id}", response_model=AdminTripListItemResponse)
def update_admin_trip_endpoint(
    trip_id: UUID,
    payload: TripUpdate,
    db: Session = Depends(get_db),
) -> AdminTripListItemResponse:
    return update_admin_trip(db, trip_id, payload)


@router.delete("/trips/{trip_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_admin_trip_endpoint(
    trip_id: UUID,
    db: Session = Depends(get_db),
) -> None:
    delete_admin_trip(db, trip_id)


@router.get("/itinerary-items", response_model=list[AdminItineraryItemListItemResponse])
def list_admin_itinerary_items_endpoint(
    q: str | None = Query(default=None, min_length=1),
    db: Session = Depends(get_db),
) -> list[AdminItineraryItemListItemResponse]:
    return list_admin_itinerary_items(db, q=q)


@router.put("/itinerary-items/{item_id}", response_model=AdminItineraryItemListItemResponse)
def update_admin_itinerary_item_endpoint(
    item_id: UUID,
    payload: ItineraryItemUpdate,
    db: Session = Depends(get_db),
) -> AdminItineraryItemListItemResponse:
    return update_admin_itinerary_item(db, item_id, payload)


@router.delete("/itinerary-items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_admin_itinerary_item_endpoint(
    item_id: UUID,
    db: Session = Depends(get_db),
) -> None:
    delete_admin_itinerary_item(db, item_id)


@router.get("/chat-sessions", response_model=list[AdminChatSessionListItemResponse])
def list_admin_chat_sessions_endpoint(
    q: str | None = Query(default=None, min_length=1),
    db: Session = Depends(get_db),
) -> list[AdminChatSessionListItemResponse]:
    return list_admin_chat_sessions(db, q=q)


@router.get("/chat-sessions/{session_id}", response_model=AdminChatSessionDetailResponse)
def get_admin_chat_session_endpoint(
    session_id: UUID,
    db: Session = Depends(get_db),
) -> AdminChatSessionDetailResponse:
    return get_admin_chat_session(db, session_id)


@router.delete("/chat-sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_admin_chat_session_endpoint(
    session_id: UUID,
    db: Session = Depends(get_db),
) -> None:
    delete_admin_chat_session(db, session_id)
