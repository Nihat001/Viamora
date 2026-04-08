from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.itinerary import ItineraryItem, TripDay
from app.models.user import User
from app.schemas.replanning import (
    ReplanningApplyResponse,
    ReplanningConflictResponse,
    ReplanningPreviewResponse,
    ReplanningScoreBreakdown,
    ReplanningSuggestionResponse,
)
from app.services.place_service import get_normalized_place_details
from app.services.preference_service import get_preference
from app.services.recommendation_service import get_trip_recommendations
from app.services.trip_service import get_trip, get_trip_planner

SEVERITY_POINTS = {"high": Decimal("24"), "medium": Decimal("16"), "low": Decimal("10")}
PACE_CAPACITY_HOURS = {"slow": Decimal("4.5"), "relaxed": Decimal("4.5"), "moderate": Decimal("6.0"), "balanced": Decimal("6.0"), "fast": Decimal("8.0"), "packed": Decimal("8.5")}


@dataclass(slots=True)
class GeneratedSuggestion:
    response: ReplanningSuggestionResponse
    payload: dict


@dataclass(slots=True)
class GeneratedPreview:
    response: ReplanningPreviewResponse
    suggestions: dict[str, GeneratedSuggestion]


def _pace_hours(preference_pace: str | None) -> Decimal:
    return PACE_CAPACITY_HOURS.get((preference_pace or "").strip().lower(), Decimal("6.0"))


def _make_conflict_id(conflict_type: str, day_number: int | None, affected_item_ids: list[UUID]) -> str:
    suffix = "-".join(str(item_id)[:8] for item_id in affected_item_ids) or "day"
    return f"{conflict_type}-{day_number or 'trip'}-{suffix}"


def _make_suggestion_id(conflict_id: str, action_type: str, token: str) -> str:
    return f"{conflict_id}:{action_type}:{token}"


def _duration_seconds(day) -> int:
    return int(day.scheduled_duration_seconds or 0)


def _travel_seconds(day) -> int:
    return sum(segment.duration_seconds or 0 for segment in day.route_segments)


def _day_capacity_seconds(pace: str | None) -> int:
    return int(_pace_hours(pace) * Decimal("3600"))


def _reindex_day(day: TripDay) -> None:
    ordered = sorted(day.itinerary_items, key=lambda item: (item.order_index, item.created_at))
    for index, item in enumerate(ordered, start=1):
        item.order_index = index


def _swap_item_order(first: ItineraryItem, second: ItineraryItem) -> None:
    first_index = first.order_index
    first.order_index = second.order_index
    second.order_index = first_index


def _lightest_other_day(trip, source_day_id: UUID) -> TripDay | None:
    options = [day for day in trip.trip_days if day.id != source_day_id]
    if not options:
        return None
    return min(options, key=lambda day: (len(day.itinerary_items), day.day_number))


def _add_suggestion(store: dict[str, GeneratedSuggestion], suggestion: GeneratedSuggestion) -> None:
    if suggestion.response.id not in store:
        store[suggestion.response.id] = suggestion


def _build_breakdown(*, resolution: Decimal, weather: Decimal = Decimal("0"), schedule: Decimal = Decimal("0"), route: Decimal = Decimal("0"), budget: Decimal = Decimal("0"), fit: Decimal = Decimal("0")) -> ReplanningScoreBreakdown:
    total = resolution + weather + schedule + route + budget + fit
    return ReplanningScoreBreakdown(
        resolution_gain=resolution,
        weather_improvement=weather,
        schedule_recovery=schedule,
        route_improvement=route,
        budget_improvement=budget,
        recommendation_fit=fit,
        total=total,
    )


def _apply_replace_item_place(item: ItineraryItem, external_place_id: str) -> None:
    old_place_name = item.place_name
    replacement = get_normalized_place_details(external_place_id)
    item.external_place_id = replacement.external_place_id
    item.place_name = replacement.name
    item.formatted_address = replacement.formatted_address
    item.latitude = replacement.latitude
    item.longitude = replacement.longitude
    item.place_types = replacement.types
    item.primary_type = replacement.primary_type
    item.place_rating = replacement.rating
    item.google_maps_uri = replacement.google_maps_uri
    if item.title.strip().lower() == old_place_name.strip().lower():
        item.title = replacement.name


def _build_preview(db: Session, user: User, trip_id: UUID) -> GeneratedPreview:
    trip = get_trip(db, user, trip_id)
    trip_planner = get_trip_planner(db, user, trip_id)
    preference = get_preference(db, user)
    conflicts: list[ReplanningConflictResponse] = []
    suggestions: dict[str, GeneratedSuggestion] = {}
    notes: list[str] = []
    budget_conflict_added = False

    for day in trip_planner.trip_days:
        if day.weather and day.weather.suitability_label in {"caution", "warning"}:
            notes.append(f"Day {day.day_number} has forecast conditions that may justify adaptive replanning.")

        for item in day.itinerary_items:
            weather_context = item.weather_context
            if weather_context and weather_context.weather_sensitive and weather_context.suitability_label in {"caution", "warning"}:
                conflict = ReplanningConflictResponse(
                    id=_make_conflict_id("weather_conflict", day.day_number, [item.id]),
                    conflict_type="weather_conflict",
                    severity="high" if weather_context.suitability_label == "warning" else "medium",
                    day_number=day.day_number,
                    day_date=day.date.isoformat(),
                    affected_item_ids=[item.id],
                    reason_code="outdoor_weather_risk",
                    summary=f"{item.title} is exposed to unfavorable weather on Day {day.day_number}.",
                )
                conflicts.append(conflict)
                fallback_category = "museum" if item.item_type in {"sightseeing", "activity"} else None
                recs = get_trip_recommendations(db, user, trip_id, category=fallback_category, day=day.day_number, limit=5)
                replacement = next((rec for rec in recs.recommendations if rec.external_place_id != item.external_place_id and rec.weather_fit_label in {"strong", "suitable", "neutral"}), None)
                if replacement:
                    breakdown = _build_breakdown(resolution=SEVERITY_POINTS[conflict.severity], weather=Decimal("18"), schedule=Decimal("6"), fit=Decimal("10"))
                    suggestion = ReplanningSuggestionResponse(
                        id=_make_suggestion_id(conflict.id, "replace_item_place", replacement.external_place_id),
                        conflict_id=conflict.id,
                        action_type="replace_item_place",
                        target_day_number=day.day_number,
                        affected_item_ids=[item.id],
                        score=breakdown.total,
                        proposal_summary=f"Replace {item.title} with {replacement.name}.",
                        explanation_text=f"{item.title} is flagged because the forecast is unfavorable. Replacing it with {replacement.name} keeps the day more weather-safe while preserving planning value.",
                        score_breakdown=breakdown,
                        replacement_place_id=replacement.external_place_id,
                        replacement_place_name=replacement.name,
                        replacement_place_type=replacement.primary_type,
                        replacement_place_address=replacement.formatted_address,
                    )
                    _add_suggestion(suggestions, GeneratedSuggestion(suggestion, {"action": "replace_item_place", "item_id": item.id, "external_place_id": replacement.external_place_id}))

                other_day = _lightest_other_day(trip, day.id)
                if other_day:
                    breakdown = _build_breakdown(resolution=Decimal("14"), weather=Decimal("8"), schedule=Decimal("8"))
                    suggestion = ReplanningSuggestionResponse(
                        id=_make_suggestion_id(conflict.id, "move_item_to_day", str(other_day.id)),
                        conflict_id=conflict.id,
                        action_type="move_item_to_day",
                        target_day_number=other_day.day_number,
                        affected_item_ids=[item.id],
                        score=breakdown.total,
                        proposal_summary=f"Move {item.title} to Day {other_day.day_number}.",
                        explanation_text=f"{item.title} is affected by the Day {day.day_number} forecast. Moving it to Day {other_day.day_number} reduces weather pressure while keeping the item in your plan.",
                        score_breakdown=breakdown,
                    )
                    _add_suggestion(suggestions, GeneratedSuggestion(suggestion, {"action": "move_item_to_day", "item_id": item.id, "target_day_id": other_day.id}))

        capacity = _day_capacity_seconds(preference.pace)
        if _duration_seconds(day) + _travel_seconds(day) > capacity:
            affected = [item.id for item in day.itinerary_items]
            conflict = ReplanningConflictResponse(
                id=_make_conflict_id("schedule_pressure", day.day_number, affected[:2]),
                conflict_type="schedule_pressure",
                severity="high" if _duration_seconds(day) + _travel_seconds(day) > capacity + 3600 else "medium",
                day_number=day.day_number,
                day_date=day.date.isoformat(),
                affected_item_ids=affected,
                reason_code="time_overflow",
                summary=f"Day {day.day_number} looks overloaded once activity time and travel are combined.",
            )
            conflicts.append(conflict)
            movable = day.itinerary_items[-1] if day.itinerary_items else None
            other_day = _lightest_other_day(trip, day.id)
            if movable and other_day:
                breakdown = _build_breakdown(resolution=SEVERITY_POINTS[conflict.severity], schedule=Decimal("18"))
                suggestion = ReplanningSuggestionResponse(
                    id=_make_suggestion_id(conflict.id, "move_item_to_day", str(other_day.id)),
                    conflict_id=conflict.id,
                    action_type="move_item_to_day",
                    target_day_number=other_day.day_number,
                    affected_item_ids=[movable.id],
                    score=breakdown.total,
                    proposal_summary=f"Move {movable.title} to Day {other_day.day_number}.",
                    explanation_text=f"Day {day.day_number} is too dense. Moving {movable.title} to Day {other_day.day_number} frees time and makes the schedule more realistic.",
                    score_breakdown=breakdown,
                )
                _add_suggestion(suggestions, GeneratedSuggestion(suggestion, {"action": "move_item_to_day", "item_id": movable.id, "target_day_id": other_day.id}))
            if movable:
                breakdown = _build_breakdown(resolution=Decimal("12"), schedule=Decimal("14"), budget=Decimal("4"))
                suggestion = ReplanningSuggestionResponse(
                    id=_make_suggestion_id(conflict.id, "remove_item", str(movable.id)),
                    conflict_id=conflict.id,
                    action_type="remove_item",
                    target_day_number=day.day_number,
                    affected_item_ids=[movable.id],
                    score=breakdown.total,
                    proposal_summary=f"Defer {movable.title}.",
                    explanation_text=f"Day {day.day_number} is overloaded. Deferring {movable.title} immediately reduces schedule pressure and travel burden.",
                    score_breakdown=breakdown,
                )
                _add_suggestion(suggestions, GeneratedSuggestion(suggestion, {"action": "remove_item", "item_id": movable.id}))

        for segment in day.route_segments:
            if (segment.duration_seconds or 0) >= 2700 or (segment.distance_meters or 0) >= 15000:
                affected_ids = [segment.from_item_id, segment.to_item_id]
                to_item = next((item for item in day.itinerary_items if item.id == segment.to_item_id), None)
                conflict = ReplanningConflictResponse(
                    id=_make_conflict_id("route_inefficiency", day.day_number, affected_ids),
                    conflict_type="route_inefficiency",
                    severity="high" if (segment.duration_seconds or 0) >= 3600 else "medium",
                    day_number=day.day_number,
                    day_date=day.date.isoformat(),
                    affected_item_ids=affected_ids,
                    reason_code="excessive_travel_burden",
                    summary=f"Two consecutive stops on Day {day.day_number} create heavy travel overhead.",
                )
                conflicts.append(conflict)
                if to_item:
                    recs = get_trip_recommendations(db, user, trip_id, category=to_item.primary_type or to_item.item_type, day=day.day_number, limit=5)
                    replacement = next((rec for rec in recs.recommendations if rec.external_place_id != to_item.external_place_id and rec.proximity_label in {"very near", "near", "moderate"}), None)
                    if replacement:
                        breakdown = _build_breakdown(resolution=SEVERITY_POINTS[conflict.severity], route=Decimal("18"), fit=Decimal("8"))
                        suggestion = ReplanningSuggestionResponse(
                            id=_make_suggestion_id(conflict.id, "replace_item_place", replacement.external_place_id),
                            conflict_id=conflict.id,
                            action_type="replace_item_place",
                            target_day_number=day.day_number,
                            affected_item_ids=[to_item.id],
                            score=breakdown.total,
                            proposal_summary=f"Replace {to_item.title} with closer stop {replacement.name}.",
                            explanation_text=f"The current stop sequence creates too much travel. Replacing {to_item.title} with {replacement.name} should keep the day tighter and reduce travel burden.",
                            score_breakdown=breakdown,
                            replacement_place_id=replacement.external_place_id,
                            replacement_place_name=replacement.name,
                            replacement_place_type=replacement.primary_type,
                            replacement_place_address=replacement.formatted_address,
                        )
                        _add_suggestion(suggestions, GeneratedSuggestion(suggestion, {"action": "replace_item_place", "item_id": to_item.id, "external_place_id": replacement.external_place_id}))

        if (not budget_conflict_added) and trip_planner.total_budget is not None and (trip_planner.estimated_total_cost or Decimal("0")) > trip_planner.total_budget:
            expensive_item = max(day.itinerary_items, key=lambda item: item.estimated_cost or Decimal("0"), default=None)
            if expensive_item:
                budget_conflict_added = True
                conflict = ReplanningConflictResponse(
                    id=_make_conflict_id("budget_pressure", day.day_number, [expensive_item.id]),
                    conflict_type="budget_pressure",
                    severity="medium",
                    day_number=day.day_number,
                    day_date=day.date.isoformat(),
                    affected_item_ids=[expensive_item.id],
                    reason_code="trip_budget_exceeded",
                    summary="Planned costs are exceeding the trip budget target.",
                )
                conflicts.append(conflict)
                recs = get_trip_recommendations(db, user, trip_id, category=expensive_item.primary_type or expensive_item.item_type, day=day.day_number, limit=5)
                replacement = next((rec for rec in recs.recommendations if rec.external_place_id != expensive_item.external_place_id and (rec.estimated_cost_hint or Decimal("0")) < (expensive_item.estimated_cost or Decimal("18"))), None)
                if replacement:
                    breakdown = _build_breakdown(resolution=Decimal("14"), budget=Decimal("18"), fit=Decimal("8"))
                    suggestion = ReplanningSuggestionResponse(
                        id=_make_suggestion_id(conflict.id, "replace_item_place", replacement.external_place_id),
                        conflict_id=conflict.id,
                        action_type="replace_item_place",
                        target_day_number=day.day_number,
                        affected_item_ids=[expensive_item.id],
                        score=breakdown.total,
                        proposal_summary=f"Replace {expensive_item.title} with lower-cost option {replacement.name}.",
                        explanation_text=f"The current plan is over budget. Replacing {expensive_item.title} with {replacement.name} should reduce cost pressure while keeping the day useful.",
                        score_breakdown=breakdown,
                        replacement_place_id=replacement.external_place_id,
                        replacement_place_name=replacement.name,
                        replacement_place_type=replacement.primary_type,
                        replacement_place_address=replacement.formatted_address,
                    )
                    _add_suggestion(suggestions, GeneratedSuggestion(suggestion, {"action": "replace_item_place", "item_id": expensive_item.id, "external_place_id": replacement.external_place_id}))

        for index in range(len(day.itinerary_items) - 1):
            current = day.itinerary_items[index]
            nxt = day.itinerary_items[index + 1]
            segment = next((seg for seg in day.route_segments if seg.from_item_id == current.id and seg.to_item_id == nxt.id), None)
            if not current.end_time or not nxt.start_time:
                continue
            end_dt = datetime.combine(day.date, current.end_time)
            start_dt = datetime.combine(day.date, nxt.start_time)
            required_gap = timedelta(seconds=(segment.duration_seconds or 0) + 900 if segment else 900)
            if start_dt - end_dt < required_gap:
                conflict = ReplanningConflictResponse(
                    id=_make_conflict_id("sequence_conflict", day.day_number, [current.id, nxt.id]),
                    conflict_type="sequence_conflict",
                    severity="medium",
                    day_number=day.day_number,
                    day_date=day.date.isoformat(),
                    affected_item_ids=[current.id, nxt.id],
                    reason_code="insufficient_transition_gap",
                    summary=f"Day {day.day_number} has too little transition time between {current.title} and {nxt.title}.",
                )
                conflicts.append(conflict)
                other_day = _lightest_other_day(trip, day.id)
                if other_day:
                    breakdown = _build_breakdown(resolution=Decimal("14"), schedule=Decimal("12"), route=Decimal("8"))
                    suggestion = ReplanningSuggestionResponse(
                        id=_make_suggestion_id(conflict.id, "move_item_to_day", str(other_day.id)),
                        conflict_id=conflict.id,
                        action_type="move_item_to_day",
                        target_day_number=other_day.day_number,
                        affected_item_ids=[nxt.id],
                        score=breakdown.total,
                        proposal_summary=f"Move {nxt.title} to Day {other_day.day_number}.",
                        explanation_text=f"The transition into {nxt.title} is too tight on Day {day.day_number}. Moving it to Day {other_day.day_number} restores a more practical sequence.",
                        score_breakdown=breakdown,
                    )
                    _add_suggestion(suggestions, GeneratedSuggestion(suggestion, {"action": "move_item_to_day", "item_id": nxt.id, "target_day_id": other_day.id}))
                breakdown = _build_breakdown(resolution=Decimal("12"), schedule=Decimal("10"), route=Decimal("10"))
                suggestion = ReplanningSuggestionResponse(
                    id=_make_suggestion_id(conflict.id, "swap_item_order", str(nxt.id)),
                    conflict_id=conflict.id,
                    action_type="swap_item_order",
                    target_day_number=day.day_number,
                    affected_item_ids=[current.id, nxt.id],
                    score=breakdown.total,
                    proposal_summary=f"Swap the order of {current.title} and {nxt.title}.",
                    explanation_text=f"The current transition is too tight. Swapping {current.title} and {nxt.title} keeps both items on Day {day.day_number} while improving sequencing pressure.",
                    score_breakdown=breakdown,
                )
                _add_suggestion(
                    suggestions,
                    GeneratedSuggestion(
                        suggestion,
                        {"action": "swap_item_order", "first_item_id": current.id, "second_item_id": nxt.id},
                    ),
                )

    sorted_conflicts = sorted(conflicts, key=lambda conflict: (SEVERITY_POINTS[conflict.severity], conflict.day_number or 0), reverse=True)
    sorted_suggestions = sorted((entry.response for entry in suggestions.values()), key=lambda suggestion: (suggestion.score, suggestion.action_type), reverse=True)
    response = ReplanningPreviewResponse(trip_id=trip.id, generated_at=datetime.now(timezone.utc), notes=notes, conflicts=sorted_conflicts, suggestions=sorted_suggestions)
    return GeneratedPreview(response=response, suggestions=suggestions)


def get_replanning_preview(db: Session, user: User, trip_id: UUID) -> ReplanningPreviewResponse:
    return _build_preview(db, user, trip_id).response


def apply_replanning_suggestion(db: Session, user: User, trip_id: UUID, suggestion_id: str) -> ReplanningApplyResponse:
    trip = get_trip(db, user, trip_id)
    generated = _build_preview(db, user, trip_id)
    selected = generated.suggestions.get(suggestion_id)
    if selected is None:
        raise HTTPException(status_code=404, detail="Replanning suggestion not found.")

    payload = selected.payload
    if payload["action"] == "replace_item_place":
        item = next(item for day in trip.trip_days for item in day.itinerary_items if item.id == payload["item_id"])
        _apply_replace_item_place(item, payload["external_place_id"])
    elif payload["action"] == "move_item_to_day":
        item = next(item for day in trip.trip_days for item in day.itinerary_items if item.id == payload["item_id"])
        source_day = next(day for day in trip.trip_days if day.id == item.trip_day_id)
        target_day = next(day for day in trip.trip_days if day.id == payload["target_day_id"])
        if item in source_day.itinerary_items:
            source_day.itinerary_items.remove(item)
        if item not in target_day.itinerary_items:
            target_day.itinerary_items.append(item)
        item.trip_day = target_day
        item.trip_day_id = target_day.id
        item.order_index = len(target_day.itinerary_items) + 1
        _reindex_day(source_day)
        _reindex_day(target_day)
    elif payload["action"] == "swap_item_order":
        first_item = next(item for day in trip.trip_days for item in day.itinerary_items if item.id == payload["first_item_id"])
        second_item = next(item for day in trip.trip_days for item in day.itinerary_items if item.id == payload["second_item_id"])
        if first_item.trip_day_id != second_item.trip_day_id:
            raise HTTPException(status_code=400, detail="Swap suggestions must stay within the same trip day.")
        day = next(day for day in trip.trip_days if day.id == first_item.trip_day_id)
        _swap_item_order(first_item, second_item)
        _reindex_day(day)
    elif payload["action"] == "remove_item":
        item = next(item for day in trip.trip_days for item in day.itinerary_items if item.id == payload["item_id"])
        source_day = next(day for day in trip.trip_days if day.id == item.trip_day_id)
        if item in source_day.itinerary_items:
            source_day.itinerary_items.remove(item)
        db.delete(item)
        _reindex_day(source_day)
    else:
        raise HTTPException(status_code=400, detail="Unsupported replanning action.")

    db.commit()
    return ReplanningApplyResponse(
        applied_suggestion_id=suggestion_id,
        message="Replanning suggestion applied.",
        trip=get_trip_planner(db, user, trip_id),
    )
