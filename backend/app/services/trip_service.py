from datetime import timedelta
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, selectinload

from app.models.itinerary import TripDay
from app.models.trip import Trip
from app.models.user import User
from app.schemas.trip import TripCreate, TripUpdate


def _validate_trip_dates(start_date, end_date) -> None:
    if end_date < start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="End date must be on or after start date.",
        )


def _sync_trip_days(trip: Trip) -> None:
    existing_days = {day.date: day for day in trip.trip_days}
    desired_dates = []

    current_date = trip.start_date
    day_number = 1
    while current_date <= trip.end_date:
        desired_dates.append(current_date)
        day = existing_days.get(current_date)
        if day:
            day.day_number = day_number
        else:
            trip.trip_days.append(TripDay(date=current_date, day_number=day_number))
        current_date += timedelta(days=1)
        day_number += 1

    trip.trip_days[:] = [day for day in trip.trip_days if day.date in desired_dates]


def _get_trip_for_user(db: Session, user: User, trip_id: UUID) -> Trip:
    trip = (
        db.query(Trip)
        .options(
            selectinload(Trip.trip_days).selectinload(TripDay.itinerary_items),
        )
        .filter(Trip.id == trip_id, Trip.user_id == user.id)
        .first()
    )
    if trip is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trip not found.",
        )
    return trip


def create_trip(db: Session, user: User, payload: TripCreate) -> Trip:
    _validate_trip_dates(payload.start_date, payload.end_date)

    trip = Trip(
        user_id=user.id,
        title=payload.title.strip(),
        destination_city=payload.destination_city.strip(),
        start_date=payload.start_date,
        end_date=payload.end_date,
        total_budget=payload.total_budget,
        notes=payload.notes,
        status=payload.status.strip().lower(),
    )
    _sync_trip_days(trip)

    db.add(trip)
    db.commit()
    return _get_trip_for_user(db, user, trip.id)


def list_trips(db: Session, user: User) -> list[Trip]:
    return (
        db.query(Trip)
        .filter(Trip.user_id == user.id)
        .order_by(Trip.start_date.asc(), Trip.created_at.desc())
        .all()
    )


def get_trip(db: Session, user: User, trip_id: UUID) -> Trip:
    return _get_trip_for_user(db, user, trip_id)


def list_trip_days(db: Session, user: User, trip_id: UUID) -> list[TripDay]:
    trip = _get_trip_for_user(db, user, trip_id)
    return trip.trip_days


def update_trip(db: Session, user: User, trip_id: UUID, payload: TripUpdate) -> Trip:
    trip = _get_trip_for_user(db, user, trip_id)
    updates = payload.model_dump(exclude_unset=True)

    start_date = updates.get("start_date", trip.start_date)
    end_date = updates.get("end_date", trip.end_date)
    _validate_trip_dates(start_date, end_date)

    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
            if field == "status":
                value = value.lower()
        setattr(trip, field, value)

    _sync_trip_days(trip)
    db.commit()
    return _get_trip_for_user(db, user, trip_id)


def delete_trip(db: Session, user: User, trip_id: UUID) -> None:
    trip = _get_trip_for_user(db, user, trip_id)
    db.delete(trip)
    db.commit()
