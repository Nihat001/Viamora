from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from math import asin, cos, radians, sin, sqrt
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.itinerary import ItineraryItem, TripDay
from app.models.trip import Trip
from app.models.user import User
from app.schemas.place import PlaceSearchResult
from app.schemas.recommendation import (
    RecommendationListResponse,
    RecommendationResult,
    RecommendationScoreBreakdown,
)
from app.services.google_places_service import get_place_details
from app.services.preference_service import get_preference
from app.services.place_service import search_trip_attractions
from app.services.trip_service import get_trip
from app.services.weather_service import build_trip_weather_bundle

INTEREST_KEYWORD_MAP = {
    "museum": {"museum", "art_gallery", "history_museum", "historical_place"},
    "art": {"art_gallery", "museum", "sculpture", "public_art"},
    "history": {"history_museum", "historical_landmark", "monument", "archaeological_site"},
    "food": {"restaurant", "cafe", "bakery", "food_court", "meal_takeaway"},
    "restaurant": {"restaurant", "food_court", "meal_takeaway"},
    "cafe": {"cafe", "bakery", "tea_house"},
    "nature": {"park", "national_park", "garden", "zoo", "campground", "hiking_area", "beach"},
    "park": {"park", "garden", "national_park"},
    "zoo": {"zoo", "aquarium"},
    "garden": {"garden", "park", "botanical_garden"},
    "shopping": {"shopping_mall", "store", "market"},
    "landmark": {"tourist_attraction", "historical_landmark", "monument", "observation_deck"},
    "sightseeing": {"tourist_attraction", "historical_landmark", "monument", "observation_deck"},
    "culture": {"museum", "art_gallery", "performing_arts_theater", "historical_landmark"},
    "nightlife": {"bar", "night_club"},
}

TRAVEL_STYLE_TYPE_MAP = {
    "relaxed": {"park", "garden", "museum", "cafe", "restaurant", "art_gallery", "botanical_garden"},
    "balanced": {"tourist_attraction", "museum", "cafe", "park", "restaurant", "historical_landmark"},
    "adventurous": {"zoo", "amusement_park", "campground", "hiking_area", "beach", "observation_deck"},
    "foodie": {"restaurant", "cafe", "bakery", "bar", "market"},
    "cultural": {"museum", "art_gallery", "historical_landmark", "performing_arts_theater", "monument"},
}

PACE_HOURS = {
    "slow": Decimal("4.5"),
    "relaxed": Decimal("4.5"),
    "moderate": Decimal("6.0"),
    "balanced": Decimal("6.0"),
    "fast": Decimal("8.0"),
    "packed": Decimal("8.5"),
}

TYPE_COST_HINTS = {
    "park": Decimal("0"),
    "garden": Decimal("4"),
    "botanical_garden": Decimal("6"),
    "beach": Decimal("0"),
    "tourist_attraction": Decimal("16"),
    "museum": Decimal("18"),
    "history_museum": Decimal("16"),
    "art_gallery": Decimal("14"),
    "historical_landmark": Decimal("7"),
    "monument": Decimal("5"),
    "observation_deck": Decimal("22"),
    "zoo": Decimal("27"),
    "aquarium": Decimal("24"),
    "amusement_park": Decimal("48"),
    "restaurant": Decimal("32"),
    "cafe": Decimal("12"),
    "bakery": Decimal("7"),
    "bar": Decimal("22"),
    "shopping_mall": Decimal("28"),
    "market": Decimal("16"),
}

TYPE_DURATION_HINTS = {
    "park": Decimal("1.5"),
    "garden": Decimal("1.5"),
    "botanical_garden": Decimal("1.75"),
    "beach": Decimal("2.5"),
    "tourist_attraction": Decimal("1.5"),
    "museum": Decimal("2.0"),
    "history_museum": Decimal("2.0"),
    "art_gallery": Decimal("1.5"),
    "historical_landmark": Decimal("1.0"),
    "monument": Decimal("0.75"),
    "observation_deck": Decimal("1.0"),
    "zoo": Decimal("3.0"),
    "aquarium": Decimal("2.5"),
    "amusement_park": Decimal("4.0"),
    "restaurant": Decimal("1.5"),
    "cafe": Decimal("0.75"),
    "bakery": Decimal("0.5"),
    "shopping_mall": Decimal("2.0"),
    "market": Decimal("1.25"),
}

INDOOR_TYPES = {
    "museum",
    "history_museum",
    "art_gallery",
    "restaurant",
    "cafe",
    "bakery",
    "shopping_mall",
    "library",
    "movie_theater",
    "aquarium",
}
OUTDOOR_TYPES = {
    "park",
    "garden",
    "botanical_garden",
    "beach",
    "tourist_attraction",
    "historical_landmark",
    "monument",
    "campground",
    "hiking_area",
    "zoo",
    "amusement_park",
    "observation_deck",
}


@dataclass(slots=True)
class CandidateContext:
    selected_day: TripDay | None
    selected_day_weather: object | None
    destination_latitude: Decimal | None
    destination_longitude: Decimal | None
    destination_city: str
    requested_category: str | None
    interest_keywords: set[str]
    travel_style: str | None
    pace: str | None
    indoor_outdoor_preference: str | None
    budget_min: Decimal | None
    budget_max: Decimal | None


@dataclass(slots=True)
class ScoredReason:
    score: Decimal
    text: str
    kind: str


def _to_decimal(value: float | int | str | Decimal) -> Decimal:
    return Decimal(str(value))


def _round_score(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.1"))


def _first_type(place: PlaceSearchResult) -> str | None:
    return (place.primary_type or (place.types[0] if place.types else None) or None)


def _clean_phrase(value: str | None) -> str | None:
    if not value:
        return None
    return value.strip().lower()


def _tokenize(value: str) -> set[str]:
    cleaned = (
        value.lower()
        .replace("/", " ")
        .replace(";", " ")
        .replace(",", " ")
        .replace("-", " ")
        .replace("_", " ")
    )
    return {part for part in cleaned.split() if part}


def _place_tokens(place: PlaceSearchResult) -> set[str]:
    tokens: set[str] = set()
    tokens.update(_tokenize(place.name))
    tokens.update(_tokenize(place.formatted_address or ""))
    for place_type in place.types or []:
        tokens.update(_tokenize(place_type))
    tokens.update(_tokenize(place.primary_type or ""))
    return tokens


def _extract_interest_keywords(interests: str | None, food_preference: str | None) -> set[str]:
    parts: set[str] = set()
    for raw in [interests, food_preference]:
        if not raw:
            continue
        normalized = raw.replace("/", ",").replace(";", ",")
        for piece in normalized.split(","):
            cleaned = piece.strip().lower()
            if cleaned:
                parts.add(cleaned)
    return parts


def _candidate_queries(preference_interests: set[str], category: str | None) -> list[str]:
    queries: list[str] = []
    if category:
        queries.append(category.strip())
    queries.append("tourist attractions")

    for interest in preference_interests:
        queries.append(interest)
        mapped = INTEREST_KEYWORD_MAP.get(interest, set())
        for mapped_interest in mapped:
            queries.append(mapped_interest.replace("_", " "))

    deduped: list[str] = []
    seen: set[str] = set()
    for query in queries:
        cleaned = query.strip().lower()
        if cleaned and cleaned not in seen:
            deduped.append(query.strip())
            seen.add(cleaned)
        if len(deduped) >= 6:
            break
    return deduped


def _estimate_place_cost(place: PlaceSearchResult) -> Decimal:
    for type_name in [place.primary_type, *(place.types or [])]:
        if type_name and type_name in TYPE_COST_HINTS:
            return TYPE_COST_HINTS[type_name]
    return Decimal("18")


def _estimate_visit_duration(place: PlaceSearchResult) -> Decimal:
    for type_name in [place.primary_type, *(place.types or [])]:
        if type_name and type_name in TYPE_DURATION_HINTS:
            return TYPE_DURATION_HINTS[type_name]
    return Decimal("1.5")


def _is_outdoor(place: PlaceSearchResult) -> bool:
    type_values = {value for value in [place.primary_type, *(place.types or [])] if value}
    return bool(type_values & OUTDOOR_TYPES)


def _is_indoor(place: PlaceSearchResult) -> bool:
    type_values = {value for value in [place.primary_type, *(place.types or [])] if value}
    return bool(type_values & INDOOR_TYPES)


def _duration_for_day(day: TripDay) -> int:
    total = 0
    for item in day.itinerary_items:
        if item.start_time and item.end_time:
            start_seconds = item.start_time.hour * 3600 + item.start_time.minute * 60
            end_seconds = item.end_time.hour * 3600 + item.end_time.minute * 60
            if end_seconds > start_seconds:
                total += end_seconds - start_seconds
    return total


def _find_target_day(trip: Trip, requested_day_number: int | None) -> tuple[TripDay | None, list[str]]:
    notes: list[str] = []
    if not trip.trip_days:
        return None, ["This trip does not have any generated trip days yet."]

    if requested_day_number is not None:
        selected_day = next((day for day in trip.trip_days if day.day_number == requested_day_number), None)
        if selected_day is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Requested trip day was not found for this trip.",
            )
        notes.append(f"Recommendations tuned for Day {selected_day.day_number}.")
        return selected_day, notes

    selected_day = min(
        trip.trip_days,
        key=lambda day: (_duration_for_day(day), len(day.itinerary_items), day.day_number),
    )
    notes.append(
        f"Recommendations tuned for Day {selected_day.day_number} because it currently has the lightest schedule."
    )
    return selected_day, notes


def _haversine_km(
    latitude_a: Decimal,
    longitude_a: Decimal,
    latitude_b: Decimal,
    longitude_b: Decimal,
) -> Decimal:
    radius_km = 6371.0
    lat1 = radians(float(latitude_a))
    lon1 = radians(float(longitude_a))
    lat2 = radians(float(latitude_b))
    lon2 = radians(float(longitude_b))
    dlat = lat2 - lat1
    dlon = lon2 - lon1

    hav = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return _to_decimal(2 * radius_km * asin(sqrt(hav)))


def _anchor_item(day: TripDay | None) -> ItineraryItem | None:
    if day is None:
        return None
    items = sorted(day.itinerary_items, key=lambda item: (item.order_index, item.created_at))
    for item in reversed(items):
        if item.latitude is not None and item.longitude is not None:
            return item
    return None


def _interest_score(place: PlaceSearchResult, interest_keywords: set[str]) -> tuple[Decimal, str | None]:
    if not interest_keywords:
        return Decimal("7"), None

    tokens = _place_tokens(place)
    primary_type = _clean_phrase(_first_type(place) or "")
    best_score = Decimal("3")
    best_reason = None

    for interest in sorted(interest_keywords):
        normalized_interest = interest.replace("_", " ")
        related_terms = {term.replace("_", " ") for term in INTEREST_KEYWORD_MAP.get(interest, {interest})}

        if primary_type and primary_type in related_terms:
            return Decimal("25"), f"strongly matches your {normalized_interest} interest"

        if normalized_interest in tokens:
            if best_score < Decimal("22"):
                best_score = Decimal("22")
                best_reason = f"matches your {normalized_interest} interest"
            continue

        overlap = related_terms & tokens
        if overlap:
            overlap_term = sorted(overlap)[0]
            candidate_score = Decimal("18") if overlap_term == primary_type else Decimal("15")
            if candidate_score > best_score:
                best_score = candidate_score
                best_reason = f"connects well with your {normalized_interest} interest"

    return best_score, best_reason


def _budget_score(
    place: PlaceSearchResult,
    trip: Trip,
    selected_day: TripDay | None,
    preference_budget_min: Decimal | None,
    preference_budget_max: Decimal | None,
) -> tuple[Decimal, str, str | None]:
    estimated_cost = _estimate_place_cost(place)
    planned_cost = sum((item.estimated_cost or Decimal("0")) for day in trip.trip_days for item in day.itinerary_items)
    remaining_trip_budget = (trip.total_budget - planned_cost) if trip.total_budget is not None else None
    daily_budget = None
    if trip.total_budget is not None and trip.trip_days:
        daily_budget = trip.total_budget / Decimal(len(trip.trip_days))

    if selected_day is not None:
        planned_day_cost = sum((item.estimated_cost or Decimal("0")) for item in selected_day.itinerary_items)
        if daily_budget is not None:
            daily_budget -= planned_day_cost

    if preference_budget_max is not None:
        ratio_to_max = estimated_cost / preference_budget_max if preference_budget_max > 0 else Decimal("10")
        if ratio_to_max <= Decimal("0.45"):
            return Decimal("15"), "budget-friendly", f"looks very budget-friendly at about ${estimated_cost}"
        if ratio_to_max <= Decimal("0.8"):
            return Decimal("13"), "good fit", "sits comfortably inside your preferred budget range"
        if ratio_to_max <= Decimal("1.0"):
            return Decimal("11"), "good fit", "still fits your stated budget range"
        if ratio_to_max <= Decimal("1.25"):
            return Decimal("6"), "stretch", "is a mild stretch beyond your preferred budget range"
        return Decimal("2"), "expensive", "looks expensive relative to your preferred budget range"

    if remaining_trip_budget is not None:
        if remaining_trip_budget <= Decimal("0"):
            return Decimal("2"), "tight", "arrives after most of your trip budget is already allocated"
        remaining_ratio = estimated_cost / remaining_trip_budget
        if remaining_ratio <= Decimal("0.2"):
            return Decimal("14"), "good fit", "fits easily inside your remaining trip budget"
        if remaining_ratio <= Decimal("0.4"):
            return Decimal("11"), "good fit", "still looks manageable against the remaining trip budget"
        if remaining_ratio <= Decimal("0.7"):
            return Decimal("7"), "tight", "uses a noticeable share of the remaining trip budget"
        return Decimal("3"), "tight", "would consume too much of the remaining trip budget"

    if daily_budget is not None:
        if estimated_cost <= daily_budget * Decimal("0.3"):
            return Decimal("13"), "good fit", f"fits the current day budget comfortably at about ${estimated_cost}"
        if estimated_cost <= daily_budget * Decimal("0.6"):
            return Decimal("10"), "good fit", "still fits the current day budget"
        return Decimal("5"), "tight", f"could make Day {selected_day.day_number} feel budget-heavy"

    if preference_budget_min is not None and estimated_cost < preference_budget_min:
        return Decimal("12"), "budget-friendly", f"is one of the more affordable options at about ${estimated_cost}"
    if estimated_cost <= Decimal("10"):
        return Decimal("12"), "budget-friendly", f"is one of the more affordable options at about ${estimated_cost}"
    if estimated_cost <= Decimal("22"):
        return Decimal("9"), "moderate", None
    if estimated_cost <= Decimal("35"):
        return Decimal("6"), "premium", None
    return Decimal("4"), "premium", f"is one of the more premium stops at about ${estimated_cost}"


def _weather_score(place: PlaceSearchResult, selected_day_weather) -> tuple[Decimal, str, str | None]:
    if selected_day_weather is None or not getattr(selected_day_weather, "forecast_available", False):
        return Decimal("7"), "unknown", None

    weather = selected_day_weather

    if _is_outdoor(place):
        if weather.suitability_label == "warning":
            return Decimal("1"), "warning", "faces difficult outdoor weather conditions"
        if weather.suitability_label == "caution":
            return Decimal("6"), "caution", "may be affected by the forecast for that day"
        return Decimal("15"), "suitable", "fits the forecast well for an outdoor stop"

    if _is_indoor(place):
        if weather.suitability_label == "warning":
            return Decimal("15"), "strong", "works well as an indoor option in poor weather"
        if weather.suitability_label == "caution":
            return Decimal("14"), "strong", "stays practical even if the weather turns awkward"
        return Decimal("11"), "neutral", None

    if weather.suitability_label == "warning":
        return Decimal("5"), "caution", "deserves a little weather caution"
    if weather.suitability_label == "caution":
        return Decimal("8"), "caution", None
    return Decimal("10"), "neutral", None


def _proximity_score(
    place: PlaceSearchResult,
    selected_day: TripDay | None,
    destination_latitude: Decimal | None,
    destination_longitude: Decimal | None,
    destination_city: str,
) -> tuple[Decimal, str, str | None]:
    anchor = _anchor_item(selected_day)
    if anchor and anchor.latitude is not None and anchor.longitude is not None:
        anchor_latitude = anchor.latitude
        anchor_longitude = anchor.longitude
        anchor_label = "latest planned stop"
    else:
        anchor_latitude = destination_latitude
        anchor_longitude = destination_longitude
        anchor_label = "destination area"

    if (
        anchor_latitude is not None
        and anchor_longitude is not None
        and place.latitude is not None
        and place.longitude is not None
    ):
        distance_km = _haversine_km(anchor_latitude, anchor_longitude, place.latitude, place.longitude)
        rounded_distance = distance_km.quantize(Decimal("0.1"))
        if distance_km <= Decimal("1.2"):
            return Decimal("15"), "very near", f"is very close to your {anchor_label}, around {rounded_distance} km away"
        if distance_km <= Decimal("3.0"):
            return Decimal("13"), "near", f"is close to your {anchor_label}, around {rounded_distance} km away"
        if distance_km <= Decimal("6.0"):
            return Decimal("10"), "moderate", f"is a manageable {rounded_distance} km from your {anchor_label}"
        if distance_km <= Decimal("12.0"):
            return Decimal("6"), "far", f"is a noticeable detour at roughly {rounded_distance} km from your {anchor_label}"
        return Decimal("2"), "far", f"is quite far from your {anchor_label}, around {rounded_distance} km away"

    if place.formatted_address and destination_city.lower() in place.formatted_address.lower():
        return Decimal("8"), "same area", "still appears to sit inside your destination area"

    return Decimal("5"), "limited", None


def _time_score(place: PlaceSearchResult, selected_day: TripDay | None, pace: str | None) -> tuple[Decimal, str, str | None]:
    if selected_day is None:
        return Decimal("9"), "neutral", None

    day_capacity_hours = PACE_HOURS.get(_clean_phrase(pace) or "", Decimal("6.0"))
    scheduled_hours = Decimal(_duration_for_day(selected_day)) / Decimal("3600")
    remaining_hours = max(day_capacity_hours - scheduled_hours, Decimal("0"))
    estimated_duration = _estimate_visit_duration(place)

    if remaining_hours == Decimal("0"):
        return Decimal("2"), "tight", f"would be hard to fit into Day {selected_day.day_number} without overcrowding it"
    if estimated_duration <= remaining_hours * Decimal("0.45"):
        return Decimal("15"), "light", f"fits Day {selected_day.day_number} as a light stop"
    if estimated_duration <= remaining_hours * Decimal("0.8"):
        return Decimal("12"), "good", f"fits the remaining time on Day {selected_day.day_number} well"
    if estimated_duration <= remaining_hours:
        return Decimal("8"), "possible", f"still fits Day {selected_day.day_number}, but it would take a meaningful time block"
    if estimated_duration <= remaining_hours + Decimal("1.0"):
        return Decimal("5"), "tight", f"may make Day {selected_day.day_number} feel tight"
    return Decimal("2"), "tight", f"looks too time-heavy for Day {selected_day.day_number}"


def _category_score(
    place: PlaceSearchResult,
    travel_style: str | None,
    indoor_outdoor_preference: str | None,
    requested_category: str | None,
) -> tuple[Decimal, str | None]:
    tokens = _place_tokens(place)
    primary_type = _clean_phrase(_first_type(place) or "")
    score = Decimal("4")
    reasons: list[str] = []

    if requested_category:
        category = _clean_phrase(requested_category) or ""
        related_terms = {term.replace("_", " ") for term in INTEREST_KEYWORD_MAP.get(category, {category})}
        if primary_type and primary_type in related_terms:
            score += Decimal("7")
            reasons.append(f"directly matches the {category} category you asked for")
        elif related_terms & tokens:
            score += Decimal("4")
            reasons.append(f"still relates well to the {category} category")
        else:
            score += Decimal("1")

    style = _clean_phrase(travel_style)
    type_values = set(place.types or [])
    if place.primary_type:
        type_values.add(place.primary_type)
    if style and (type_values & TRAVEL_STYLE_TYPE_MAP.get(style, set())):
        score += Decimal("3")
        reasons.append(f"aligns with your {style} travel style")

    indoor_outdoor = _clean_phrase(indoor_outdoor_preference)
    if indoor_outdoor == "indoor" and _is_indoor(place):
        score += Decimal("3")
        reasons.append("matches your indoor preference")
    elif indoor_outdoor == "outdoor" and _is_outdoor(place):
        score += Decimal("3")
        reasons.append("matches your outdoor preference")
    elif indoor_outdoor == "mixed":
        score += Decimal("1")

    return min(score, Decimal("15")), reasons[0] if reasons else None


def _explanation_for(
    *,
    interest_score: Decimal,
    interest_reason: str | None,
    budget_score: Decimal,
    budget_reason: str | None,
    weather_score: Decimal,
    weather_reason: str | None,
    proximity_score: Decimal,
    proximity_reason: str | None,
    time_score: Decimal,
    time_reason: str | None,
    category_score: Decimal,
    category_reason: str | None,
) -> str:
    positives = [
        ScoredReason(interest_score, interest_reason, "positive") if interest_reason else None,
        ScoredReason(category_score, category_reason, "positive") if category_reason else None,
        ScoredReason(weather_score, weather_reason, "positive") if weather_reason and weather_score >= Decimal("10") else None,
        ScoredReason(proximity_score, proximity_reason, "positive") if proximity_reason and proximity_score >= Decimal("10") else None,
        ScoredReason(time_score, time_reason, "positive") if time_reason and time_score >= Decimal("10") else None,
        ScoredReason(budget_score, budget_reason, "positive") if budget_reason and budget_score >= Decimal("11") else None,
    ]
    cautions = [
        ScoredReason(weather_score, weather_reason, "caution") if weather_reason and weather_score <= Decimal("6") else None,
        ScoredReason(proximity_score, proximity_reason, "caution") if proximity_reason and proximity_score <= Decimal("6") else None,
        ScoredReason(time_score, time_reason, "caution") if time_reason and time_score <= Decimal("5") else None,
        ScoredReason(budget_score, budget_reason, "caution") if budget_reason and budget_score <= Decimal("6") else None,
    ]

    selected_positive = sorted([reason for reason in positives if reason], key=lambda item: item.score, reverse=True)[:2]
    selected_caution = sorted([reason for reason in cautions if reason], key=lambda item: item.score)[:1]

    explanation_parts = [reason.text for reason in selected_positive]
    if selected_caution:
        explanation_parts.append(f"still note that it {selected_caution[0].text}")

    if not explanation_parts:
        return "Recommended because it remains a practical match for this trip."

    if len(explanation_parts) == 1:
        return f"Recommended because it {explanation_parts[0]}."
    if len(explanation_parts) == 2:
        return f"Recommended because it {explanation_parts[0]} and {explanation_parts[1]}."
    return f"Recommended because it {explanation_parts[0]}, {explanation_parts[1]}, and {explanation_parts[2]}."


def _enrich_google_maps_uri(external_place_id: str) -> str | None:
    try:
        payload = get_place_details(external_place_id)
    except HTTPException:
        return None
    return payload.get("googleMapsUri")


def get_trip_recommendations(
    db: Session,
    user: User,
    trip_id: UUID,
    *,
    category: str | None = None,
    day: int | None = None,
    limit: int = 8,
) -> RecommendationListResponse:
    trip = get_trip(db, user, trip_id)
    preference = get_preference(db, user)
    selected_day, notes = _find_target_day(trip, day)
    weather_bundle = build_trip_weather_bundle(trip)
    weather_by_date = {summary.date: summary for summary in weather_bundle.response.day_summaries}
    selected_day_weather = weather_by_date.get(selected_day.date) if selected_day else None
    if weather_bundle.response.coverage_note:
        notes.append(weather_bundle.response.coverage_note)
    interest_keywords = _extract_interest_keywords(preference.interests, preference.food_preference)
    context = CandidateContext(
        selected_day=selected_day,
        selected_day_weather=selected_day_weather,
        destination_latitude=weather_bundle.response.latitude,
        destination_longitude=weather_bundle.response.longitude,
        destination_city=trip.destination_city,
        requested_category=category,
        interest_keywords=interest_keywords,
        travel_style=preference.travel_style,
        pace=preference.pace,
        indoor_outdoor_preference=preference.indoor_outdoor_preference,
        budget_min=preference.budget_min,
        budget_max=preference.budget_max,
    )

    candidates: dict[str, PlaceSearchResult] = {}
    provider_note_added = False
    for query in _candidate_queries(interest_keywords, category):
        try:
            places = search_trip_attractions(db, user, trip_id, q=query, category=category)
        except HTTPException as exc:
            if not provider_note_added:
                notes.append(exc.detail if isinstance(exc.detail, str) else "Candidate retrieval failed.")
                provider_note_added = True
            continue

        for place in places:
            if place.external_place_id not in candidates:
                candidates[place.external_place_id] = place
        if len(candidates) >= max(limit * 3, 15):
            break

    if not candidates:
        notes.append("No candidate places were available for recommendation scoring.")
        return RecommendationListResponse(
            trip_id=trip.id,
            destination_city=trip.destination_city,
            generated_at=datetime.now(timezone.utc),
            target_day_number=selected_day.day_number if selected_day else None,
            target_day_date=selected_day.date.isoformat() if selected_day else None,
            notes=notes,
            recommendations=[],
        )

    results: list[RecommendationResult] = []
    for place in candidates.values():
        interest_match, interest_reason = _interest_score(place, context.interest_keywords)
        budget_fit, budget_label, budget_reason = _budget_score(
            place,
            trip,
            context.selected_day,
            context.budget_min,
            context.budget_max,
        )
        weather_fit, weather_label, weather_reason = _weather_score(place, context.selected_day_weather)
        proximity_fit, proximity_label, proximity_reason = _proximity_score(
            place,
            context.selected_day,
            context.destination_latitude,
            context.destination_longitude,
            context.destination_city,
        )
        time_fit, schedule_fit_label, time_reason = _time_score(place, context.selected_day, context.pace)
        category_fit, category_reason = _category_score(
            place,
            context.travel_style,
            context.indoor_outdoor_preference,
            context.requested_category,
        )

        total_score = interest_match + budget_fit + weather_fit + proximity_fit + time_fit + category_fit
        breakdown = RecommendationScoreBreakdown(
            interest_match=_round_score(interest_match),
            budget_fit=_round_score(budget_fit),
            weather_fit=_round_score(weather_fit),
            proximity_fit=_round_score(proximity_fit),
            time_fit=_round_score(time_fit),
            category_fit=_round_score(category_fit),
            total=_round_score(total_score),
        )

        results.append(
            RecommendationResult(
                external_place_id=place.external_place_id,
                name=place.name,
                formatted_address=place.formatted_address,
                types=place.types,
                primary_type=place.primary_type,
                latitude=place.latitude,
                longitude=place.longitude,
                rating=place.rating,
                score=_round_score(total_score),
                explanation_text=_explanation_for(
                    interest_score=interest_match,
                    interest_reason=interest_reason,
                    budget_score=budget_fit,
                    budget_reason=budget_reason,
                    weather_score=weather_fit,
                    weather_reason=weather_reason,
                    proximity_score=proximity_fit,
                    proximity_reason=proximity_reason,
                    time_score=time_fit,
                    time_reason=time_reason,
                    category_score=category_fit,
                    category_reason=category_reason,
                ),
                score_breakdown=breakdown,
                budget_fit_label=budget_label,
                weather_fit_label=weather_label,
                proximity_label=proximity_label,
                schedule_fit_label=schedule_fit_label,
                estimated_cost_hint=_estimate_place_cost(place),
                target_day_number=context.selected_day.day_number if context.selected_day else None,
                target_day_date=context.selected_day.date.isoformat() if context.selected_day else None,
                google_maps_uri=None,
            )
        )

    results.sort(
        key=lambda item: (
            item.score,
            item.score_breakdown.interest_match,
            item.score_breakdown.category_fit,
            item.score_breakdown.proximity_fit,
            item.rating or Decimal("0"),
        ),
        reverse=True,
    )

    notes.append(
        "Scores combine interest, budget, weather, proximity, time, and category fit using a deterministic rule set."
    )

    top_results = results[:limit]
    for result in top_results:
        result.score = _round_score(result.score)
        result.google_maps_uri = _enrich_google_maps_uri(result.external_place_id)

    return RecommendationListResponse(
        trip_id=trip.id,
        destination_city=trip.destination_city,
        generated_at=datetime.now(timezone.utc),
        target_day_number=context.selected_day.day_number if context.selected_day else None,
        target_day_date=context.selected_day.date.isoformat() if context.selected_day else None,
        notes=notes,
        recommendations=top_results,
    )
