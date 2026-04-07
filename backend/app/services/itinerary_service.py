from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.itinerary import ItineraryItem, TripDay
from app.models.trip import Trip
from app.models.user import User
from app.schemas.itinerary import ItineraryItemCreate, ItineraryItemUpdate


def _get_trip_day_for_user(
    db: Session,
    user: User,
    trip_id: UUID,
    trip_day_id: UUID,
) -> TripDay:
    trip_day = (
        db.query(TripDay)
        .join(Trip, Trip.id == TripDay.trip_id)
        .filter(
            TripDay.id == trip_day_id,
            TripDay.trip_id == trip_id,
            Trip.user_id == user.id,
        )
        .first()
    )
    if trip_day is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trip day not found.",
        )
    return trip_day


def _get_item_for_user(db: Session, user: User, item_id: UUID) -> ItineraryItem:
    item = (
        db.query(ItineraryItem)
        .join(Trip, Trip.id == ItineraryItem.trip_id)
        .filter(ItineraryItem.id == item_id, Trip.user_id == user.id)
        .first()
    )
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Itinerary item not found.",
        )
    return item


def list_day_items(
    db: Session,
    user: User,
    trip_id: UUID,
    trip_day_id: UUID,
) -> list[ItineraryItem]:
    _get_trip_day_for_user(db, user, trip_id, trip_day_id)
    return (
        db.query(ItineraryItem)
        .filter(
            ItineraryItem.trip_id == trip_id,
            ItineraryItem.trip_day_id == trip_day_id,
        )
        .order_by(ItineraryItem.order_index.asc(), ItineraryItem.start_time.asc())
        .all()
    )


def create_day_item(
    db: Session,
    user: User,
    trip_id: UUID,
    trip_day_id: UUID,
    payload: ItineraryItemCreate,
) -> ItineraryItem:
    trip_day = _get_trip_day_for_user(db, user, trip_id, trip_day_id)
    next_order_index = (
        db.query(func.coalesce(func.max(ItineraryItem.order_index), 0))
        .filter(ItineraryItem.trip_day_id == trip_day.id)
        .scalar()
        + 1
    )

    item = ItineraryItem(
        trip_id=trip_id,
        trip_day_id=trip_day.id,
        title=payload.title.strip(),
        place_name=payload.place_name.strip(),
        start_time=payload.start_time,
        end_time=payload.end_time,
        estimated_cost=payload.estimated_cost,
        item_type=payload.item_type.strip() if payload.item_type else None,
        notes=payload.notes.strip() if payload.notes else None,
        order_index=next_order_index,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def get_item(db: Session, user: User, item_id: UUID) -> ItineraryItem:
    return _get_item_for_user(db, user, item_id)


def update_item(
    db: Session,
    user: User,
    item_id: UUID,
    payload: ItineraryItemUpdate,
) -> ItineraryItem:
    item = _get_item_for_user(db, user, item_id)
    updates = payload.model_dump(exclude_unset=True)

    start_time = updates.get("start_time", item.start_time)
    end_time = updates.get("end_time", item.end_time)
    if start_time and end_time and end_time <= start_time:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="end_time must be later than start_time",
        )

    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip() or None
        setattr(item, field, value)

    db.commit()
    db.refresh(item)
    return item


def delete_item(db: Session, user: User, item_id: UUID) -> None:
    item = _get_item_for_user(db, user, item_id)
    db.delete(item)
    db.commit()
