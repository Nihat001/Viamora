from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import re
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.chat import ChatSession
from app.models.itinerary import ItineraryItem, TripDay
from app.models.trip import Trip
from app.models.user import User
from app.schemas.itinerary import ItineraryItemCreate, ItineraryItemUpdate, ItineraryReorderRequest
from app.schemas.preference import PreferenceUpdate
from app.services.accommodation_service import (
    attach_trip_accommodation,
    list_trip_accommodations,
)
from app.services.itinerary_service import create_day_item, update_item
from app.services.place_service import attach_place_to_item, search_places
from app.services.preference_service import get_preference, update_preference
from app.services.recommendation_service import get_trip_recommendations
from app.services.replanning_service import apply_replanning_suggestion, get_replanning_preview
from app.services.trip_service import get_trip, get_trip_planner, get_trip_weather, reorder_trip_day_items


DEFAULT_EMPTY_DAY_TIME_SLOTS = (
    (time(10, 0), time(11, 30)),
    (time(13, 0), time(14, 30)),
    (time(16, 0), time(17, 30)),
)


@dataclass(slots=True)
class ToolResult:
    payload: dict
    updated_trip: object | None = None
    action_summary: str | None = None


PLACE_LIKE_ITEM_TYPES = {
    "sightseeing",
    "museum",
    "art",
    "history",
    "park",
    "garden",
    "zoo",
    "nature",
    "restaurant",
    "food",
    "cafe",
    "shopping",
    "landmark",
    "attraction",
    "cathedral",
    "church",
    "gallery",
}

GENERIC_PLACE_TERMS = {
    "art",
    "attraction",
    "beach",
    "bridge",
    "cafe",
    "castle",
    "cathedral",
    "church",
    "food",
    "gallery",
    "garden",
    "landmark",
    "market",
    "monument",
    "museum",
    "nature",
    "park",
    "restaurant",
    "shopping",
    "sightseeing",
    "square",
    "zoo",
}

PLACE_CATEGORY_ALIASES = {
    "museum": {"museum", "art", "history", "gallery"},
    "art": {"art", "museum", "gallery"},
    "history": {"history", "museum", "landmark"},
    "park": {"park", "garden", "nature"},
    "garden": {"garden", "park", "nature"},
    "zoo": {"zoo", "park", "nature"},
    "nature": {"nature", "park", "garden", "zoo"},
    "restaurant": {"restaurant", "food", "meal"},
    "food": {"food", "restaurant", "cafe", "bakery"},
    "cafe": {"cafe", "coffee", "restaurant"},
    "shopping": {"shopping", "market", "mall"},
    "sightseeing": {"sightseeing", "landmark", "attraction", "monument"},
    "landmark": {"landmark", "attraction", "monument", "sightseeing"},
    "cathedral": {"cathedral", "church", "landmark"},
    "church": {"church", "cathedral", "landmark"},
    "gallery": {"gallery", "museum", "art"},
}

RELATIVE_DAY_OFFSETS = {
    "today": 0,
    "tomorrow": 1,
    "next day": 1,
    "the next day": 1,
    "day after tomorrow": 2,
    "the day after tomorrow": 2,
}


def _trip_or_error(db: Session, user: User, session: ChatSession) -> Trip:
    if session.trip_id is None:
        raise HTTPException(status_code=400, detail="This chat session does not have an active trip context.")
    return get_trip(db, user, session.trip_id)


def _day_by_number(trip: Trip, day_number: int) -> TripDay:
    day = next((entry for entry in trip.trip_days if entry.day_number == day_number), None)
    if day is None:
        raise HTTPException(status_code=404, detail=f"Day {day_number} was not found for this trip.")
    return day


def _resolve_item(
    trip: Trip,
    *,
    item_id: str | None = None,
    item_title: str | None = None,
    day_number: int | None = None,
) -> ItineraryItem:
    if item_id:
        try:
            target_id = UUID(item_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="item_id must be a valid UUID.") from exc
        for day in trip.trip_days:
            for item in day.itinerary_items:
                if item.id == target_id:
                    return item
        raise HTTPException(status_code=404, detail="The requested itinerary item was not found.")

    if not item_title:
        raise HTTPException(status_code=400, detail="Specify item_id or item_title.")

    title_lookup = item_title.strip().lower()
    candidates = [
        item
        for day in trip.trip_days
        if day_number is None or day.day_number == day_number
        for item in day.itinerary_items
        if item.title.strip().lower() == title_lookup or item.place_name.strip().lower() == title_lookup
    ]
    if not candidates:
        raise HTTPException(status_code=404, detail=f"No itinerary item matched '{item_title}'.")
    if len(candidates) > 1:
        raise HTTPException(
            status_code=400,
            detail=f"Multiple itinerary items matched '{item_title}'. Please specify the day or use the item id.",
        )
    return candidates[0]


def _parse_time(value: str | None) -> time | None:
    if value in (None, ""):
        return None
    try:
        return time.fromisoformat(value)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Times must use HH:MM or HH:MM:SS format.") from exc


def _parse_decimal(value) -> Decimal | None:
    if value in (None, ""):
        return None
    return Decimal(str(value))


def _normalize_text(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def _normalize_place_key_text(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()


def _place_key_from_values(*, external_place_id: str | None, name: str | None, address: str | None) -> str | None:
    if external_place_id:
        return f"id:{external_place_id.strip().lower()}"
    name_key = _normalize_place_key_text(name)
    address_key = _normalize_place_key_text(address)
    if name_key or address_key:
        return f"text:{name_key}|{address_key}"
    return None


def _place_key_from_item(item: ItineraryItem) -> str | None:
    return _place_key_from_values(
        external_place_id=item.external_place_id,
        name=item.place_name or item.title,
        address=item.formatted_address,
    )


def _place_key_from_recommendation(recommendation) -> str | None:
    return _place_key_from_values(
        external_place_id=recommendation.external_place_id,
        name=recommendation.name,
        address=recommendation.formatted_address,
    )


def _tokenize_text(value: str | None) -> set[str]:
    return {token for token in _normalize_text(value).split() if token}


def _place_aliases(value: str | None) -> set[str]:
    normalized = _normalize_text(value)
    aliases = {normalized} if normalized else set()
    for key, related_values in PLACE_CATEGORY_ALIASES.items():
        if normalized == key or normalized in related_values:
            aliases.add(key)
            aliases.update(related_values)
    return aliases


def _infer_place_search_category(item_type: str | None, query: str) -> str | None:
    normalized_item_type = _normalize_text(item_type)
    if normalized_item_type in PLACE_CATEGORY_ALIASES:
        return normalized_item_type

    aliases = _place_aliases(item_type)
    if aliases:
        for key, related_values in PLACE_CATEGORY_ALIASES.items():
            if aliases.intersection({key, *related_values}):
                return key

    query_tokens = _tokenize_text(query)
    for key, related_values in PLACE_CATEGORY_ALIASES.items():
        if key in query_tokens or related_values.intersection(query_tokens):
            return key
    return None


def _looks_place_like_request(*, title: str | None, place_name: str | None, item_type: str | None) -> bool:
    if _normalize_text(item_type) in PLACE_LIKE_ITEM_TYPES:
        return True
    combined_tokens = _tokenize_text(title) | _tokenize_text(place_name)
    return bool(combined_tokens.intersection(GENERIC_PLACE_TERMS))


def _is_generic_place_query(query: str, item_type: str | None) -> bool:
    query_tokens = _tokenize_text(query)
    if not query_tokens:
        return False
    aliases = _place_aliases(item_type)
    if aliases and query_tokens.issubset(aliases | GENERIC_PLACE_TERMS):
        return True
    return query_tokens.issubset(GENERIC_PLACE_TERMS)


def _score_place_match(candidate, *, query: str, item_type: str | None) -> tuple[int, int]:
    normalized_query = _normalize_text(query)
    query_tokens = _tokenize_text(query)
    candidate_name = _normalize_text(candidate.name)
    candidate_tokens = _tokenize_text(candidate.name)
    type_tokens = _tokenize_text(candidate.primary_type)
    for candidate_type in candidate.types or []:
        type_tokens.update(_tokenize_text(candidate_type))
    score = 0

    if normalized_query and candidate_name == normalized_query:
        score += 120
    elif normalized_query and (normalized_query in candidate_name or candidate_name in normalized_query):
        score += 80

    token_overlap = len(query_tokens.intersection(candidate_tokens))
    score += token_overlap * 14

    category_aliases = _place_aliases(item_type) | _place_aliases(query)
    if category_aliases and category_aliases.intersection(type_tokens):
        score += 25

    if candidate.rating is not None:
        score += int(Decimal(candidate.rating) * 2)

    return score, token_overlap


def _select_place_match(db: Session, user: User, session: ChatSession, *, title: str, place_name: str, item_type: str | None):
    query = (place_name or title).strip()
    if not query:
        return None

    category = _infer_place_search_category(item_type, query)
    results = search_places(db, user, q=query, category=category, trip_id=session.trip_id)
    if not results:
        raise HTTPException(
            status_code=400,
            detail=f"I could not find a clear real place match for '{query}'. Please name the place more specifically.",
        )

    scored = [
        (candidate, *_score_place_match(candidate, query=query, item_type=item_type))
        for candidate in results[:6]
    ]
    scored.sort(key=lambda entry: (entry[1], entry[2], entry[0].rating or Decimal("0"), entry[0].name.lower()), reverse=True)
    top_candidate, top_score, top_overlap = scored[0]
    second_score = scored[1][1] if len(scored) > 1 else -1
    generic_query = _is_generic_place_query(query, item_type)

    if generic_query:
        if len(scored) == 1 or top_score >= second_score + 20:
            return top_candidate
        suggestions = ", ".join(candidate.name for candidate, *_ in scored[:3])
        raise HTTPException(
            status_code=400,
            detail=f"I found multiple plausible {query} options for this trip: {suggestions}. Please tell me which one you want.",
        )

    strong_name_match = top_score >= 80 or top_overlap >= 2
    close_second = len(scored) > 1 and top_score <= second_score + 10
    if strong_name_match and not close_second:
        return top_candidate

    suggestions = ", ".join(candidate.name for candidate, *_ in scored[:3])
    raise HTTPException(
        status_code=400,
        detail=f"I found more than one plausible place match for '{query}': {suggestions}. Please specify which one you want.",
    )


def _current_local_date() -> date:
    return datetime.now().astimezone().date()


def _resolve_target_day(trip: Trip, *, target_day_number: int | None = None, target_day_reference: str | None = None) -> tuple[TripDay, str | None]:
    if target_day_number is not None:
        return _day_by_number(trip, target_day_number), None

    normalized_reference = _normalize_text(target_day_reference)
    if not normalized_reference:
        raise HTTPException(status_code=400, detail="Specify either target_day_number or target_day_reference.")

    if normalized_reference in RELATIVE_DAY_OFFSETS:
        resolved_date = _current_local_date() + timedelta(days=RELATIVE_DAY_OFFSETS[normalized_reference])
        target_day = next((entry for entry in trip.trip_days if entry.date == resolved_date), None)
        if target_day is None:
            raise HTTPException(
                status_code=400,
                detail=f"{target_day_reference.strip()} resolves to {resolved_date.isoformat()}, which is outside this trip.",
            )
        return target_day, target_day_reference.strip()

    try:
        parsed_date = date.fromisoformat(target_day_reference.strip())
    except (AttributeError, ValueError) as exc:
        raise HTTPException(
            status_code=400,
            detail="target_day_reference must be a relative phrase like today/tomorrow or an ISO date such as 2026-04-09.",
        ) from exc

    target_day = next((entry for entry in trip.trip_days if entry.date == parsed_date), None)
    if target_day is None:
        raise HTTPException(
            status_code=400,
            detail=f"{parsed_date.isoformat()} is outside this trip.",
        )
    return target_day, target_day_reference.strip()


def _jsonable(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, list):
        return [_jsonable(entry) for entry in value]
    if isinstance(value, dict):
        return {key: _jsonable(entry) for key, entry in value.items()}
    if hasattr(value, "model_dump"):
        return _jsonable(value.model_dump())
    return str(value)


def _trip_summary_payload(trip_response) -> dict:
    return {
        "trip": {
            "id": str(trip_response.id),
            "title": trip_response.title,
            "destination_city": trip_response.destination_city,
            "start_date": trip_response.start_date.isoformat(),
            "end_date": trip_response.end_date.isoformat(),
            "budget": _jsonable(trip_response.total_budget),
            "estimated_total_cost": _jsonable(trip_response.estimated_total_cost),
            "total_scheduled_duration_seconds": trip_response.total_scheduled_duration_seconds,
            "selected_accommodation": _jsonable(trip_response.selected_accommodation),
        },
        "days": [
            {
                "day_number": day.day_number,
                "date": day.date.isoformat(),
                "estimated_total_cost": _jsonable(day.estimated_total_cost),
                "scheduled_duration_seconds": day.scheduled_duration_seconds,
                "weather_summary": day.weather.weather_summary if day.weather else None,
                "items": [
                    {
                        "id": str(item.id),
                        "title": item.title,
                        "place_name": item.place_name,
                        "item_type": item.item_type,
                        "start_time": item.start_time.isoformat() if item.start_time else None,
                        "end_time": item.end_time.isoformat() if item.end_time else None,
                        "estimated_cost": _jsonable(item.estimated_cost),
                    }
                    for item in day.itinerary_items
                ],
            }
            for day in trip_response.trip_days
        ],
    }


def find_empty_trip_days(trip: Trip) -> list[TripDay]:
    return [
        day
        for day in sorted(trip.trip_days, key=lambda entry: entry.day_number)
        if len(day.itinerary_items) == 0
    ]


def collect_existing_place_keys(trip: Trip) -> set[str]:
    keys: set[str] = set()
    for day in trip.trip_days:
        for item in day.itinerary_items:
            key = _place_key_from_item(item)
            if key:
                keys.add(key)
    return keys


def build_unique_recommendation_pool(recommendations, existing_place_keys: set[str]) -> list:
    unique_recommendations = []
    seen_keys = set(existing_place_keys)

    for recommendation in recommendations:
        key = _place_key_from_recommendation(recommendation)
        if not key or key in seen_keys:
            continue
        unique_recommendations.append(recommendation)
        seen_keys.add(key)

    return unique_recommendations


def _recommendation_note(recommendation) -> str:
    explanation = (recommendation.explanation_text or "").strip()
    if explanation:
        return f"Added by AI assistant. {explanation}"
    return "Added by AI assistant because it matches your interests and fits this trip context."


def _created_item_payload(item: ItineraryItem, recommendation, reason: str) -> dict:
    return {
        "title": item.title,
        "place_name": item.place_name,
        "start_time": item.start_time.isoformat() if item.start_time else None,
        "end_time": item.end_time.isoformat() if item.end_time else None,
        "reason": reason,
        "external_place_id": item.external_place_id or recommendation.external_place_id,
    }


def _create_recommended_item_for_day(
    db: Session,
    user: User,
    trip: Trip,
    day: TripDay,
    recommendation,
    slot_index: int,
) -> dict | None:
    start_time, end_time = DEFAULT_EMPTY_DAY_TIME_SLOTS[
        min(slot_index, len(DEFAULT_EMPTY_DAY_TIME_SLOTS) - 1)
    ]
    reason = _recommendation_note(recommendation)
    item_type = recommendation.primary_type or (recommendation.types[0] if recommendation.types else None)
    created = create_day_item(
        db,
        user,
        trip.id,
        day.id,
        ItineraryItemCreate(
            title=recommendation.name,
            place_name=recommendation.name,
            start_time=start_time,
            end_time=end_time,
            estimated_cost=recommendation.estimated_cost_hint,
            item_type=item_type,
            notes=reason,
        ),
    )

    try:
        attached = attach_place_to_item(db, user, created.id, recommendation.external_place_id)
    except HTTPException:
        db.delete(created)
        db.commit()
        return None

    return _created_item_payload(attached, recommendation, reason)


def create_recommended_items_for_day(
    db: Session,
    user: User,
    trip: Trip,
    day: TripDay,
    selected_recommendations: list,
) -> list[dict]:
    created_items = []
    for index, recommendation in enumerate(selected_recommendations):
        created_payload = _create_recommended_item_for_day(
            db,
            user,
            trip,
            day,
            recommendation,
            index,
        )
        if created_payload:
            created_items.append(created_payload)
    return created_items


def _fill_empty_trip_days(
    db: Session,
    user: User,
    trip: Trip,
    *,
    items_per_day: int = 3,
    only_empty_days: bool = True,
) -> ToolResult:
    normalized_items_per_day = min(max(int(items_per_day or 3), 1), 3)
    target_days = find_empty_trip_days(trip) if only_empty_days else sorted(trip.trip_days, key=lambda entry: entry.day_number)
    skipped_days = []

    if not target_days:
        message = "No empty trip days were found, so I left the itinerary unchanged."
        return ToolResult(
            payload={
                "filled_days": [],
                "skipped_days": [],
                "message": message,
            },
            action_summary=message,
        )

    existing_place_keys = collect_existing_place_keys(trip)
    candidates_by_day: dict[int, list] = {}
    cursors_by_day: dict[int, int] = {}

    for day in target_days:
        try:
            recommendation_response = get_trip_recommendations(
                db,
                user,
                trip.id,
                day=day.day_number,
                limit=min(max(normalized_items_per_day * 3, 8), 12),
            )
        except HTTPException as exc:
            skipped_days.append(
                {
                    "trip_day_id": str(day.id),
                    "day_number": day.day_number,
                    "reason": exc.detail if isinstance(exc.detail, str) else "Recommendations were unavailable.",
                }
            )
            continue

        candidates = build_unique_recommendation_pool(
            recommendation_response.recommendations,
            existing_place_keys,
        )
        if not candidates:
            skipped_days.append(
                {
                    "trip_day_id": str(day.id),
                    "day_number": day.day_number,
                    "reason": "No unique place-backed recommendations were available.",
                }
            )
            continue
        candidates_by_day[day.day_number] = candidates
        cursors_by_day[day.day_number] = 0

    selections_by_day: dict[int, list] = {day.day_number: [] for day in target_days}
    selected_place_keys = set(existing_place_keys)

    for _round_index in range(normalized_items_per_day):
        for day in target_days:
            candidates = candidates_by_day.get(day.day_number, [])
            cursor = cursors_by_day.get(day.day_number, 0)
            selected = None

            while cursor < len(candidates):
                candidate = candidates[cursor]
                cursor += 1
                key = _place_key_from_recommendation(candidate)
                if key and key not in selected_place_keys:
                    selected = candidate
                    selected_place_keys.add(key)
                    break

            cursors_by_day[day.day_number] = cursor
            if selected is not None:
                selections_by_day[day.day_number].append(selected)

    filled_days = []
    for day in target_days:
        selected_recommendations = selections_by_day.get(day.day_number, [])
        if not selected_recommendations:
            if not any(entry["day_number"] == day.day_number for entry in skipped_days):
                skipped_days.append(
                    {
                        "trip_day_id": str(day.id),
                        "day_number": day.day_number,
                        "reason": "Not enough unique recommendations remained after duplicate checks.",
                    }
                )
            continue

        created_items = create_recommended_items_for_day(
            db,
            user,
            trip,
            day,
            selected_recommendations,
        )
        if created_items:
            filled_days.append(
                {
                    "trip_day_id": str(day.id),
                    "day_number": day.day_number,
                    "items_added": created_items,
                }
            )
        else:
            skipped_days.append(
                {
                    "trip_day_id": str(day.id),
                    "day_number": day.day_number,
                    "reason": "The selected recommendations could not be attached as real places.",
                }
            )

    planner = get_trip_planner(db, user, trip.id)
    filled_day_parts = [
        f"Day {entry['day_number']} ({len(entry['items_added'])} place{'s' if len(entry['items_added']) != 1 else ''})"
        for entry in filled_days
    ]
    total_added = sum(len(entry["items_added"]) for entry in filled_days)

    if total_added:
        message = (
            f"Done - I filled {', '.join(filled_day_parts)} with {total_added} suggested "
            f"place{'s' if total_added != 1 else ''}. I avoided duplicates and left already planned days unchanged."
        )
    else:
        message = "I could not find unique place-backed recommendations to add, so I left the itinerary unchanged."

    return ToolResult(
        payload={
            "filled_days": filled_days,
            "skipped_days": skipped_days,
            "message": message,
        },
        updated_trip=planner if total_added else None,
        action_summary=message,
    )


def get_tool_definitions() -> list[dict]:
    return [
        {
            "type": "function",
            "name": "get_trip_summary",
            "description": "Get a grounded summary of the active trip, including days, items, costs, and selected accommodation.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "type": "function",
            "name": "get_trip_weather",
            "description": "Get trip weather summaries and weather notes for the active trip.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "type": "function",
            "name": "get_trip_recommendations",
            "description": "Get ranked place recommendations for the active trip. Use this to explain recommendation logic or find a candidate place.",
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {"type": "string"},
                    "day_number": {"type": "integer", "minimum": 1},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 8},
                },
                "additionalProperties": False,
            },
        },
        {
            "type": "function",
            "name": "get_replanning_preview",
            "description": "Inspect detected conflicts and ranked replanning suggestions for the active trip.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "type": "function",
            "name": "get_selected_accommodation",
            "description": "Get the currently selected accommodation for the active trip.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "type": "function",
            "name": "search_trip_places",
            "description": "Search real places in the trip context for a destination, museum, restaurant, landmark, or similar stop.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "category": {"type": "string"},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
        {
            "type": "function",
            "name": "search_trip_accommodations",
            "description": "Search accommodation options for the active trip dates and destination.",
            "parameters": {
                "type": "object",
                "properties": {
                    "budget_max": {"type": "number"},
                    "min_rating": {"type": "number"},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 8},
                },
                "additionalProperties": False,
            },
        },
        {
            "type": "function",
            "name": "create_itinerary_item",
            "description": "Create a new itinerary item on a specific trip day. Only use when the user clearly asks to add something. If the request is for a real place or place category such as a museum, restaurant, park, or landmark, prefer a place-backed item and provide selected_place_external_id when you have a clear place match.",
            "parameters": {
                "type": "object",
                "properties": {
                    "day_number": {"type": "integer", "minimum": 1},
                    "title": {"type": "string"},
                    "place_name": {"type": "string"},
                    "start_time": {"type": "string"},
                    "end_time": {"type": "string"},
                    "estimated_cost": {"type": "number"},
                    "item_type": {"type": "string"},
                    "notes": {"type": "string"},
                    "selected_place_external_id": {"type": "string"},
                },
                "required": ["day_number", "title", "place_name"],
                "additionalProperties": False,
            },
        },
        {
            "type": "function",
            "name": "fill_empty_trip_days",
            "description": "Fill empty trip days with multiple unique, place-backed recommendations. Use this directly when the user clearly asks to fill, complete, plan, or add recommendations to empty days. Do not use this for vague brainstorming questions.",
            "parameters": {
                "type": "object",
                "properties": {
                    "items_per_day": {"type": "integer", "minimum": 1, "maximum": 3},
                    "only_empty_days": {"type": "boolean"},
                },
                "additionalProperties": False,
            },
        },
        {
            "type": "function",
            "name": "update_itinerary_item",
            "description": "Update an existing itinerary item. Use only with clear user intent and a specific target item.",
            "parameters": {
                "type": "object",
                "properties": {
                    "item_id": {"type": "string"},
                    "item_title": {"type": "string"},
                    "day_number": {"type": "integer", "minimum": 1},
                    "title": {"type": "string"},
                    "place_name": {"type": "string"},
                    "start_time": {"type": "string"},
                    "end_time": {"type": "string"},
                    "estimated_cost": {"type": "number"},
                    "item_type": {"type": "string"},
                    "notes": {"type": "string"},
                },
                "additionalProperties": False,
            },
        },
        {
            "type": "function",
            "name": "move_itinerary_item_to_day",
            "description": "Move an itinerary item from its current day to another day. Ask for clarification if the item is ambiguous. For phrases like today, tomorrow, next day, or the day after tomorrow, pass target_day_reference instead of guessing a day number.",
            "parameters": {
                "type": "object",
                "properties": {
                    "item_id": {"type": "string"},
                    "item_title": {"type": "string"},
                    "from_day_number": {"type": "integer", "minimum": 1},
                    "target_day_number": {"type": "integer", "minimum": 1},
                    "target_day_reference": {"type": "string"},
                },
                "additionalProperties": False,
            },
        },
        {
            "type": "function",
            "name": "attach_place_to_item",
            "description": "Attach a selected real place result to an itinerary item.",
            "parameters": {
                "type": "object",
                "properties": {
                    "item_id": {"type": "string"},
                    "item_title": {"type": "string"},
                    "day_number": {"type": "integer", "minimum": 1},
                    "external_place_id": {"type": "string"},
                },
                "required": ["external_place_id"],
                "additionalProperties": False,
            },
        },
        {
            "type": "function",
            "name": "attach_accommodation_to_trip",
            "description": "Attach a selected accommodation option to the active trip.",
            "parameters": {
                "type": "object",
                "properties": {
                    "accommodation_id": {"type": "string"},
                },
                "required": ["accommodation_id"],
                "additionalProperties": False,
            },
        },
        {
            "type": "function",
            "name": "apply_replanning_suggestion",
            "description": "Apply a specific replanning suggestion by suggestion id. Only do this if the user clearly asked to apply it.",
            "parameters": {
                "type": "object",
                "properties": {
                    "suggestion_id": {"type": "string"},
                },
                "required": ["suggestion_id"],
                "additionalProperties": False,
            },
        },
        {
            "type": "function",
            "name": "update_user_preferences",
            "description": "Update the user's travel preferences. Use this when the user clearly states preference changes.",
            "parameters": {
                "type": "object",
                "properties": {
                    "budget_min": {"type": "number"},
                    "budget_max": {"type": "number"},
                    "interests": {"type": "string"},
                    "travel_style": {"type": "string"},
                    "pace": {"type": "string"},
                    "transport_preference": {"type": "string"},
                    "food_preference": {"type": "string"},
                    "indoor_outdoor_preference": {"type": "string"},
                },
                "additionalProperties": False,
            },
        },
    ]


def execute_chat_tool(
    db: Session,
    user: User,
    session: ChatSession,
    *,
    name: str,
    arguments: dict,
) -> ToolResult:
    trip = _trip_or_error(db, user, session) if name != "update_user_preferences" else None

    if name == "get_trip_summary":
        planner = get_trip_planner(db, user, session.trip_id)
        return ToolResult(payload=_trip_summary_payload(planner))

    if name == "get_trip_weather":
        weather = get_trip_weather(db, user, session.trip_id)
        return ToolResult(payload=_jsonable(weather))

    if name == "get_trip_recommendations":
        recommendations = get_trip_recommendations(
            db,
            user,
            session.trip_id,
            category=arguments.get("category"),
            day=arguments.get("day_number"),
            limit=int(arguments.get("limit") or 5),
        )
        return ToolResult(payload=_jsonable(recommendations))

    if name == "get_replanning_preview":
        preview = get_replanning_preview(db, user, session.trip_id)
        return ToolResult(payload=_jsonable(preview))

    if name == "get_selected_accommodation":
        planner = get_trip_planner(db, user, session.trip_id)
        return ToolResult(payload={"selected_accommodation": _jsonable(planner.selected_accommodation)})

    if name == "search_trip_places":
        places = search_places(
            db,
            user,
            q=arguments["query"],
            category=arguments.get("category"),
            trip_id=session.trip_id,
        )
        return ToolResult(
            payload={
                "results": [
                    {
                        "external_place_id": place.external_place_id,
                        "name": place.name,
                        "formatted_address": place.formatted_address,
                        "primary_type": place.primary_type,
                        "rating": _jsonable(place.rating),
                    }
                    for place in places[:6]
                ]
            }
        )

    if name == "search_trip_accommodations":
        results = list_trip_accommodations(
            db,
            user,
            session.trip_id,
            budget_max=_parse_decimal(arguments.get("budget_max")),
            min_rating=_parse_decimal(arguments.get("min_rating")),
            limit=int(arguments.get("limit") or 6),
        )
        return ToolResult(payload={"results": _jsonable(results)})

    if name == "create_itinerary_item":
        day = _day_by_number(trip, int(arguments["day_number"]))
        selected_place_external_id = arguments.get("selected_place_external_id")
        auto_selected_place = None
        if not selected_place_external_id and _looks_place_like_request(
            title=arguments.get("title"),
            place_name=arguments.get("place_name"),
            item_type=arguments.get("item_type"),
        ):
            auto_selected_place = _select_place_match(
                db,
                user,
                session,
                title=arguments["title"],
                place_name=arguments["place_name"],
                item_type=arguments.get("item_type"),
            )
            selected_place_external_id = auto_selected_place.external_place_id
        created = create_day_item(
            db,
            user,
            trip.id,
            day.id,
            ItineraryItemCreate(
                title=arguments["title"],
                place_name=arguments["place_name"],
                start_time=_parse_time(arguments.get("start_time")),
                end_time=_parse_time(arguments.get("end_time")),
                estimated_cost=_parse_decimal(arguments.get("estimated_cost")),
                item_type=arguments.get("item_type"),
                notes=arguments.get("notes"),
            ),
        )
        attached_place_name = None
        if selected_place_external_id:
            attached_item = attach_place_to_item(db, user, created.id, selected_place_external_id)
            attached_place_name = attached_item.place_name
        planner = get_trip_planner(db, user, trip.id)
        action_summary = f"Added {created.title} to Day {day.day_number}."
        if attached_place_name:
            action_summary = f"Added {created.title} to Day {day.day_number} and attached {attached_place_name} as the real place."
        return ToolResult(
            payload={
                "created_item_id": str(created.id),
                "day_number": day.day_number,
                "attached_place_external_id": selected_place_external_id,
                "attached_place_name": attached_place_name,
                "place_match_mode": "explicit" if arguments.get("selected_place_external_id") else ("auto" if auto_selected_place else None),
            },
            updated_trip=planner,
            action_summary=action_summary,
        )

    if name == "fill_empty_trip_days":
        return _fill_empty_trip_days(
            db,
            user,
            trip,
            items_per_day=int(arguments.get("items_per_day") or 3),
            only_empty_days=arguments.get("only_empty_days", True) is not False,
        )

    if name == "update_itinerary_item":
        item = _resolve_item(
            trip,
            item_id=arguments.get("item_id"),
            item_title=arguments.get("item_title"),
            day_number=arguments.get("day_number"),
        )
        updated = update_item(
            db,
            user,
            item.id,
            ItineraryItemUpdate(
                title=arguments.get("title"),
                place_name=arguments.get("place_name"),
                start_time=_parse_time(arguments.get("start_time")),
                end_time=_parse_time(arguments.get("end_time")),
                estimated_cost=_parse_decimal(arguments.get("estimated_cost")),
                item_type=arguments.get("item_type"),
                notes=arguments.get("notes"),
            ),
        )
        planner = get_trip_planner(db, user, trip.id)
        return ToolResult(
            payload={"updated_item_id": str(updated.id)},
            updated_trip=planner,
            action_summary=f"Updated {updated.title}.",
        )

    if name == "move_itinerary_item_to_day":
        item = _resolve_item(
            trip,
            item_id=arguments.get("item_id"),
            item_title=arguments.get("item_title"),
            day_number=arguments.get("from_day_number"),
        )
        target_day_number = arguments.get("target_day_number")
        target_day, target_reference = _resolve_target_day(
            trip,
            target_day_number=int(target_day_number) if target_day_number is not None else None,
            target_day_reference=arguments.get("target_day_reference"),
        )
        if item.trip_day_id == target_day.id:
            if target_reference:
                raise HTTPException(
                    status_code=400,
                    detail=f"{item.title} is already scheduled for {target_reference} (Day {target_day.day_number} / {target_day.date.isoformat()}). Did you mean the following day instead?",
                )
            raise HTTPException(
                status_code=400,
                detail=f"{item.title} is already scheduled for Day {target_day.day_number} / {target_day.date.isoformat()}.",
            )
        current_day = next(day for day in trip.trip_days if day.id == item.trip_day_id)
        item.trip_day_id = target_day.id
        item.trip_day = target_day
        next_order_index = (
            db.query(func.coalesce(func.max(ItineraryItem.order_index), 0))
            .filter(ItineraryItem.trip_day_id == target_day.id)
            .scalar()
            + 1
        )
        item.order_index = next_order_index
        source_ids = [entry.id for entry in sorted(current_day.itinerary_items, key=lambda value: (value.order_index, value.created_at)) if entry.id != item.id]
        if source_ids:
            reorder_trip_day_items(db, user, trip.id, current_day.id, ItineraryReorderRequest(item_ids=source_ids))
        db.commit()
        planner = get_trip_planner(db, user, trip.id)
        return ToolResult(
            payload={"moved_item_id": str(item.id), "target_day_number": target_day.day_number},
            updated_trip=planner,
            action_summary=f"Moved {item.title} to Day {target_day.day_number}.",
        )

    if name == "attach_place_to_item":
        item = _resolve_item(
            trip,
            item_id=arguments.get("item_id"),
            item_title=arguments.get("item_title"),
            day_number=arguments.get("day_number"),
        )
        attach_place_to_item(db, user, item.id, arguments["external_place_id"])
        planner = get_trip_planner(db, user, trip.id)
        return ToolResult(
            payload={"item_id": str(item.id), "external_place_id": arguments["external_place_id"]},
            updated_trip=planner,
            action_summary=f"Attached a real place to {item.title}.",
        )

    if name == "attach_accommodation_to_trip":
        planner = attach_trip_accommodation(db, user, session.trip_id, arguments["accommodation_id"])
        return ToolResult(
            payload={"selected_accommodation": _jsonable(planner.selected_accommodation)},
            updated_trip=planner,
            action_summary=f"Selected {planner.selected_accommodation.name} as the trip stay." if planner.selected_accommodation else "Attached the accommodation to the trip.",
        )

    if name == "apply_replanning_suggestion":
        applied = apply_replanning_suggestion(db, user, session.trip_id, arguments["suggestion_id"])
        return ToolResult(
            payload={"message": applied.message, "applied_suggestion_id": applied.applied_suggestion_id},
            updated_trip=applied.trip,
            action_summary=applied.message,
        )

    if name == "update_user_preferences":
        updated = update_preference(
            db,
            user,
            PreferenceUpdate(
                budget_min=_parse_decimal(arguments.get("budget_min")),
                budget_max=_parse_decimal(arguments.get("budget_max")),
                interests=arguments.get("interests"),
                travel_style=arguments.get("travel_style"),
                pace=arguments.get("pace"),
                transport_preference=arguments.get("transport_preference"),
                food_preference=arguments.get("food_preference"),
                indoor_outdoor_preference=arguments.get("indoor_outdoor_preference"),
            ),
        )
        return ToolResult(
            payload={
                "preferences": {
                    "budget_min": _jsonable(updated.budget_min),
                    "budget_max": _jsonable(updated.budget_max),
                    "interests": updated.interests,
                    "travel_style": updated.travel_style,
                    "pace": updated.pace,
                    "transport_preference": updated.transport_preference,
                    "food_preference": updated.food_preference,
                    "indoor_outdoor_preference": updated.indoor_outdoor_preference,
                }
            },
            action_summary="Updated your travel preferences.",
        )

    raise HTTPException(status_code=400, detail=f"Unsupported chat tool '{name}'.")


def build_chat_system_prompt(user: User, session: ChatSession, trip_summary: dict | None = None) -> str:
    trip_context_line = (
        f"Active trip context is available for trip {trip_summary['trip']['title']} in {trip_summary['trip']['destination_city']} from {trip_summary['trip']['start_date']} to {trip_summary['trip']['end_date']}."
        if trip_summary
        else "No active trip context is attached to this session."
    )
    return (
        "You are the Viamora planner assistant. "
        "You are a task-oriented travel-planning chatbot, not a general assistant. "
        "Stay grounded in the authenticated user's own planner data and the available tools. "
        "Use tools whenever a question depends on trip facts, itinerary state, recommendations, replanning, weather, or accommodation. "
        "Never invent unsupported data or capabilities. "
        "If a request is ambiguous, especially for state-changing actions, ask a concise clarifying question instead of guessing. "
        "Only call state-changing tools when the user clearly asked to make a change or explicitly confirmed it. "
        "When the user clearly says to fill, complete, plan, or add recommendations to empty days, call fill_empty_trip_days directly and do not ask extra questions. "
        "For vague questions such as what could I do on empty days, suggest options only and do not modify the itinerary. "
        "If a provider or tool is unavailable, explain that honestly and continue with the available planner context. "
        "When you apply a change, say clearly what changed and mention the day or item affected. "
        "When the user asks to add a real place or place category such as a museum, park, restaurant, or landmark, prefer a place-backed planner item if there is a clear match; otherwise ask a clarification question. "
        "Resolve relative temporal phrases like today, tomorrow, next day, and the day after tomorrow against the actual trip calendar rather than the current item's existing day. "
        f"The authenticated user is {user.full_name}. "
        f"{trip_context_line}"
    )
