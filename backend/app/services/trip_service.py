from datetime import datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, selectinload

from app.models.itinerary import ItineraryItem, TripDay
from app.models.trip import Trip
from app.models.user import User
from app.schemas.itinerary import ItineraryItemResponse, ItineraryReorderRequest
from app.schemas.trip import RouteSegmentResponse, TripCreate, TripDayResponse, TripResponse, TripUpdate
from app.schemas.weather import DayWeatherSummaryResponse, TripWeatherResponse
from app.services.google_routes_service import DEFAULT_TRAVEL_MODE, compute_route
from app.services.weather_service import build_item_weather_context, build_trip_weather_bundle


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


def _sort_day_items(items: list[ItineraryItem]) -> list[ItineraryItem]:
    return sorted(items, key=lambda item: (item.order_index, item.start_time or time.max, item.created_at))


def _duration_seconds(start_time: time | None, end_time: time | None) -> int:
    if not start_time or not end_time:
        return 0

    start = datetime.combine(datetime.min.date(), start_time)
    end = datetime.combine(datetime.min.date(), end_time)
    if end <= start:
        return 0
    return int((end - start).total_seconds())


def _parse_google_duration(duration_value: str | None) -> int | None:
    if not duration_value:
        return None
    cleaned = duration_value.removesuffix("s")
    try:
        return int(float(cleaned))
    except ValueError:
        return None


def _build_route_segment(from_item: ItineraryItem, to_item: ItineraryItem) -> RouteSegmentResponse | None:
    if (
        from_item.latitude is None
        or from_item.longitude is None
        or to_item.latitude is None
        or to_item.longitude is None
    ):
        return None

    response = compute_route(
        (from_item.latitude, from_item.longitude),
        (to_item.latitude, to_item.longitude),
    )
    if not response:
        return None

    routes = response.get("routes") or []
    if not routes:
        return None

    route = routes[0]
    return RouteSegmentResponse(
        from_item_id=from_item.id,
        to_item_id=to_item.id,
        distance_meters=route.get("distanceMeters"),
        duration_seconds=_parse_google_duration(route.get("duration")),
        travel_mode=DEFAULT_TRAVEL_MODE.lower(),
    )


def _build_day_response(
    day: TripDay,
    weather_summary: DayWeatherSummaryResponse | None = None,
    weather_entries: list | None = None,
) -> TripDayResponse:
    ordered_items = _sort_day_items(list(day.itinerary_items))
    day_cost_total = Decimal("0.00")
    scheduled_duration_seconds = 0
    route_segments: list[RouteSegmentResponse] = []
    itinerary_items: list[ItineraryItemResponse] = []

    for item in ordered_items:
        if item.estimated_cost is not None:
            day_cost_total += item.estimated_cost
        scheduled_duration_seconds += _duration_seconds(item.start_time, item.end_time)

    for index in range(len(ordered_items) - 1):
        segment = _build_route_segment(ordered_items[index], ordered_items[index + 1])
        if segment is not None:
            route_segments.append(segment)

    for item in ordered_items:
        item_payload = ItineraryItemResponse.model_validate(item).model_dump()
        item_payload["weather_context"] = build_item_weather_context(
            day,
            item,
            weather_summary,
            weather_entries or [],
        )
        itinerary_items.append(ItineraryItemResponse(**item_payload))

    return TripDayResponse(
        id=day.id,
        trip_id=day.trip_id,
        day_number=day.day_number,
        date=day.date,
        estimated_cost=day.estimated_cost,
        weather_summary=(weather_summary.weather_summary if weather_summary else day.weather_summary),
        weather=weather_summary,
        estimated_total_cost=day_cost_total,
        scheduled_duration_seconds=scheduled_duration_seconds,
        route_segments=route_segments,
        itinerary_items=itinerary_items,
    )


def _build_trip_response(trip: Trip) -> TripResponse:
    from app.services.accommodation_service import build_selected_accommodation

    weather_bundle = build_trip_weather_bundle(trip)
    weather_by_date = {
        summary.date: summary for summary in weather_bundle.response.day_summaries
    }
    day_responses = [
        _build_day_response(
            day,
            weather_summary=weather_by_date.get(day.date),
            weather_entries=weather_bundle.entries_by_date.get(day.date, []),
        )
        for day in trip.trip_days
    ]
    estimated_total_cost = sum(
        ((day.estimated_total_cost or Decimal("0.00")) for day in day_responses),
        Decimal("0.00"),
    )
    total_scheduled_duration_seconds = sum(day.scheduled_duration_seconds for day in day_responses)

    return TripResponse(
        id=trip.id,
        user_id=trip.user_id,
        title=trip.title,
        destination_city=trip.destination_city,
        start_date=trip.start_date,
        end_date=trip.end_date,
        total_budget=trip.total_budget,
        notes=trip.notes,
        status=trip.status,
        estimated_total_cost=estimated_total_cost,
        total_scheduled_duration_seconds=total_scheduled_duration_seconds,
        weather_coverage_note=weather_bundle.response.coverage_note,
        selected_accommodation=build_selected_accommodation(trip),
        created_at=trip.created_at,
        updated_at=trip.updated_at,
        trip_days=day_responses,
    )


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


def get_trip_planner(db: Session, user: User, trip_id: UUID) -> TripResponse:
    trip = _get_trip_for_user(db, user, trip_id)
    return _build_trip_response(trip)


def get_trip_weather(db: Session, user: User, trip_id: UUID) -> TripWeatherResponse:
    trip = _get_trip_for_user(db, user, trip_id)
    return build_trip_weather_bundle(trip).response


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


def reorder_trip_day_items(
    db: Session,
    user: User,
    trip_id: UUID,
    trip_day_id: UUID,
    payload: ItineraryReorderRequest,
) -> TripDayResponse:
    trip = _get_trip_for_user(db, user, trip_id)
    trip_day = next((day for day in trip.trip_days if day.id == trip_day_id), None)
    if trip_day is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trip day not found.",
        )

    existing_items = _sort_day_items(list(trip_day.itinerary_items))
    existing_item_ids = [item.id for item in existing_items]
    requested_item_ids = payload.item_ids

    if set(existing_item_ids) != set(requested_item_ids) or len(existing_item_ids) != len(requested_item_ids):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reorder payload must include every itinerary item in the trip day exactly once.",
        )

    by_id = {item.id: item for item in existing_items}
    for index, item_id in enumerate(requested_item_ids, start=1):
        by_id[item_id].order_index = index

    db.commit()
    db.refresh(trip)
    refreshed_day = next(day for day in trip.trip_days if day.id == trip_day_id)
    weather_bundle = build_trip_weather_bundle(trip)
    weather_summary = next(
        (summary for summary in weather_bundle.response.day_summaries if summary.date == refreshed_day.date),
        None,
    )
    return _build_day_response(
        refreshed_day,
        weather_summary=weather_summary,
        weather_entries=weather_bundle.entries_by_date.get(refreshed_day.date, []),
    )
