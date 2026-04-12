from __future__ import annotations

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, selectinload

from app.models.chat import ChatSession
from app.models.itinerary import ItineraryItem, TripDay
from app.models.trip import Trip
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
from app.schemas.chat import ChatMessageResponse
from app.schemas.itinerary import ItineraryItemUpdate
from app.schemas.preference import PreferenceResponse, PreferenceUpdate
from app.schemas.trip import TripUpdate
from app.services.itinerary_service import update_item
from app.services.preference_service import update_preference
from app.services.trip_service import update_trip


def get_admin_overview(db: Session) -> AdminOverviewResponse:
    return AdminOverviewResponse(
        user_count=db.query(func.count(User.id)).scalar() or 0,
        admin_user_count=db.query(func.count(User.id)).filter(User.is_admin.is_(True)).scalar() or 0,
        trip_count=db.query(func.count(Trip.id)).scalar() or 0,
        itinerary_item_count=db.query(func.count(ItineraryItem.id)).scalar() or 0,
        chat_session_count=db.query(func.count(ChatSession.id)).scalar() or 0,
        accommodation_attached_trip_count=(
            db.query(func.count(Trip.id))
            .filter(Trip.accommodation_external_id.is_not(None))
            .scalar()
            or 0
        ),
    )


def _build_admin_user_response(user: User) -> AdminUserListItemResponse:
    return AdminUserListItemResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_admin=user.is_admin,
        created_at=user.created_at,
        trip_count=len(user.trips),
        chat_session_count=len(user.chat_sessions),
        preference=PreferenceResponse.model_validate(user.preference) if user.preference else None,
    )


def list_admin_users(db: Session, q: str | None = None) -> list[AdminUserListItemResponse]:
    query = (
        db.query(User)
        .options(
            selectinload(User.preference),
            selectinload(User.trips),
            selectinload(User.chat_sessions),
        )
        .order_by(User.created_at.desc())
    )
    if q:
        pattern = f"%{q.strip()}%"
        query = query.filter(
            or_(
                User.email.ilike(pattern),
                User.full_name.ilike(pattern),
            )
        )

    return [_build_admin_user_response(user) for user in query.all()]


def _get_admin_user(db: Session, user_id: UUID) -> User:
    user = (
        db.query(User)
        .options(
            selectinload(User.preference),
            selectinload(User.trips),
            selectinload(User.chat_sessions),
        )
        .filter(User.id == user_id)
        .first()
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return user


def update_admin_user(
    db: Session,
    current_admin: User,
    user_id: UUID,
    payload: AdminUserUpdate,
) -> AdminUserListItemResponse:
    user = _get_admin_user(db, user_id)
    existing_user = (
        db.query(User)
        .filter(User.email == payload.email.lower(), User.id != user.id)
        .first()
    )
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Another user already uses this email address.",
        )
    if current_admin.id == user.id and not payload.is_admin:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot remove your own admin access.",
        )

    user.email = payload.email.lower()
    user.full_name = payload.full_name.strip()
    user.is_admin = payload.is_admin
    db.add(user)
    db.commit()
    db.refresh(user)
    return _build_admin_user_response(_get_admin_user(db, user.id))


def update_admin_user_preference(
    db: Session,
    user_id: UUID,
    payload: PreferenceUpdate,
) -> PreferenceResponse:
    user = _get_admin_user(db, user_id)
    preference = update_preference(db, user, payload)
    return PreferenceResponse.model_validate(preference)


def delete_admin_user(db: Session, current_admin: User, user_id: UUID) -> None:
    user = _get_admin_user(db, user_id)
    if current_admin.id == user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own account from the admin dashboard.",
        )
    db.delete(user)
    db.commit()


def _build_admin_trip_response(trip: Trip) -> AdminTripListItemResponse:
    return AdminTripListItemResponse(
        id=trip.id,
        user_id=trip.user_id,
        user_email=trip.user.email,
        user_full_name=trip.user.full_name,
        title=trip.title,
        destination_city=trip.destination_city,
        start_date=trip.start_date,
        end_date=trip.end_date,
        total_budget=trip.total_budget,
        status=trip.status,
        trip_day_count=len(trip.trip_days),
        itinerary_item_count=sum(len(day.itinerary_items) for day in trip.trip_days),
        chat_session_count=len(trip.chat_sessions),
        selected_accommodation_name=trip.accommodation_name,
        created_at=trip.created_at,
        updated_at=trip.updated_at,
    )


def _trip_query(db: Session):
    return (
        db.query(Trip)
        .options(
            selectinload(Trip.user),
            selectinload(Trip.chat_sessions),
            selectinload(Trip.trip_days).selectinload(TripDay.itinerary_items),
        )
    )


def list_admin_trips(db: Session, q: str | None = None) -> list[AdminTripListItemResponse]:
    query = _trip_query(db).order_by(Trip.updated_at.desc(), Trip.created_at.desc())
    if q:
        pattern = f"%{q.strip()}%"
        query = query.join(Trip.user).filter(
            or_(
                Trip.title.ilike(pattern),
                Trip.destination_city.ilike(pattern),
                User.email.ilike(pattern),
                User.full_name.ilike(pattern),
            )
        )
    return [_build_admin_trip_response(trip) for trip in query.all()]


def _get_admin_trip(db: Session, trip_id: UUID) -> Trip:
    trip = _trip_query(db).filter(Trip.id == trip_id).first()
    if trip is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found.")
    return trip


def update_admin_trip(db: Session, trip_id: UUID, payload: TripUpdate) -> AdminTripListItemResponse:
    trip = _get_admin_trip(db, trip_id)
    update_trip(db, trip.user, trip_id, payload)
    return _build_admin_trip_response(_get_admin_trip(db, trip_id))


def delete_admin_trip(db: Session, trip_id: UUID) -> None:
    trip = _get_admin_trip(db, trip_id)
    db.delete(trip)
    db.commit()


def _build_admin_item_response(item: ItineraryItem) -> AdminItineraryItemListItemResponse:
    return AdminItineraryItemListItemResponse(
        id=item.id,
        trip_id=item.trip_id,
        trip_day_id=item.trip_day_id,
        user_id=item.trip.user_id,
        user_email=item.trip.user.email,
        trip_title=item.trip.title,
        day_number=item.trip_day.day_number,
        day_date=item.trip_day.date,
        title=item.title,
        place_name=item.place_name,
        item_type=item.item_type,
        start_time=item.start_time,
        end_time=item.end_time,
        estimated_cost=item.estimated_cost,
        notes=item.notes,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def _item_query(db: Session):
    return (
        db.query(ItineraryItem)
        .join(ItineraryItem.trip)
        .join(Trip.user)
        .join(ItineraryItem.trip_day)
        .options(
            selectinload(ItineraryItem.trip).selectinload(Trip.user),
            selectinload(ItineraryItem.trip_day),
        )
    )


def list_admin_itinerary_items(
    db: Session,
    q: str | None = None,
) -> list[AdminItineraryItemListItemResponse]:
    query = _item_query(db).order_by(ItineraryItem.updated_at.desc(), ItineraryItem.created_at.desc())
    if q:
        pattern = f"%{q.strip()}%"
        query = query.filter(
            or_(
                ItineraryItem.title.ilike(pattern),
                ItineraryItem.place_name.ilike(pattern),
                Trip.title.ilike(pattern),
                User.email.ilike(pattern),
            )
        )
    return [_build_admin_item_response(item) for item in query.all()]


def _get_admin_item(db: Session, item_id: UUID) -> ItineraryItem:
    item = _item_query(db).filter(ItineraryItem.id == item_id).first()
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Itinerary item not found.")
    return item


def update_admin_itinerary_item(
    db: Session,
    item_id: UUID,
    payload: ItineraryItemUpdate,
) -> AdminItineraryItemListItemResponse:
    item = _get_admin_item(db, item_id)
    update_item(db, item.trip.user, item_id, payload)
    return _build_admin_item_response(_get_admin_item(db, item_id))


def delete_admin_itinerary_item(db: Session, item_id: UUID) -> None:
    item = _get_admin_item(db, item_id)
    db.delete(item)
    db.commit()


def _build_chat_session_list_response(session: ChatSession) -> AdminChatSessionListItemResponse:
    last_message = session.messages[-1] if session.messages else None
    last_preview = None
    if last_message is not None:
        last_preview = last_message.content[:160]
        if len(last_message.content) > 160:
            last_preview = f"{last_preview}..."

    return AdminChatSessionListItemResponse(
        id=session.id,
        user_id=session.user_id,
        user_email=session.user.email,
        user_full_name=session.user.full_name,
        trip_id=session.trip_id,
        trip_title=session.trip.title if session.trip else None,
        message_count=len(session.messages),
        last_message_preview=last_preview,
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


def _chat_session_query(db: Session):
    return (
        db.query(ChatSession)
        .options(
            selectinload(ChatSession.user),
            selectinload(ChatSession.trip),
            selectinload(ChatSession.messages),
        )
    )


def list_admin_chat_sessions(
    db: Session,
    q: str | None = None,
) -> list[AdminChatSessionListItemResponse]:
    query = _chat_session_query(db).order_by(ChatSession.updated_at.desc(), ChatSession.created_at.desc())
    if q:
        pattern = f"%{q.strip()}%"
        query = query.join(ChatSession.user).outerjoin(ChatSession.trip).filter(
            or_(
                User.email.ilike(pattern),
                User.full_name.ilike(pattern),
                Trip.title.ilike(pattern),
            )
        )
    return [_build_chat_session_list_response(session) for session in query.all()]


def _get_admin_chat_session(db: Session, session_id: UUID) -> ChatSession:
    session = _chat_session_query(db).filter(ChatSession.id == session_id).first()
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat session not found.")
    return session


def get_admin_chat_session(db: Session, session_id: UUID) -> AdminChatSessionDetailResponse:
    session = _get_admin_chat_session(db, session_id)
    return AdminChatSessionDetailResponse(
        id=session.id,
        user_id=session.user_id,
        user_email=session.user.email,
        user_full_name=session.user.full_name,
        trip_id=session.trip_id,
        trip_title=session.trip.title if session.trip else None,
        created_at=session.created_at,
        updated_at=session.updated_at,
        messages=[ChatMessageResponse.model_validate(message) for message in session.messages],
    )


def delete_admin_chat_session(db: Session, session_id: UUID) -> None:
    session = _get_admin_chat_session(db, session_id)
    db.delete(session)
    db.commit()
