from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.itinerary import ItineraryItem
from app.models.trip import Trip
from app.models.user import User
from app.schemas.place import PlaceDetailsResponse, PlaceSearchResult
from app.services.google_places_service import get_place_details, search_text


def _to_decimal(value) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))


def _normalize_place(payload: dict) -> PlaceSearchResult:
    location = payload.get("location") or {}
    display_name = payload.get("displayName") or {}
    return PlaceSearchResult(
        external_place_id=payload.get("id", ""),
        name=display_name.get("text") or payload.get("formattedAddress") or "Unnamed place",
        formatted_address=payload.get("formattedAddress"),
        types=payload.get("types") or [],
        primary_type=payload.get("primaryType"),
        latitude=_to_decimal(location.get("latitude")),
        longitude=_to_decimal(location.get("longitude")),
        rating=_to_decimal(payload.get("rating")),
    )


def _normalize_place_details(payload: dict) -> PlaceDetailsResponse:
    base = _normalize_place(payload)
    opening_hours = ((payload.get("regularOpeningHours") or {}).get("weekdayDescriptions")) or []
    editorial_summary = (payload.get("editorialSummary") or {}).get("text")
    return PlaceDetailsResponse(
        **base.model_dump(),
        google_maps_uri=payload.get("googleMapsUri"),
        website_uri=payload.get("websiteUri"),
        editorial_summary=editorial_summary,
        opening_info=opening_hours,
    )


def _build_search_query(
    q: str,
    *,
    category: str | None = None,
    destination: str | None = None,
) -> str:
    query = q.strip()
    if not query:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Search query cannot be empty.",
        )

    parts = []
    if category:
        parts.append(category.strip())
    parts.append(query)
    if destination:
        parts.append(f"in {destination.strip()}")
    return " ".join(part for part in parts if part)


def _get_trip_for_user(db: Session, user: User, trip_id: UUID) -> Trip:
    trip = db.query(Trip).filter(Trip.id == trip_id, Trip.user_id == user.id).first()
    if trip is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found.")
    return trip


def search_places(
    db: Session,
    user: User,
    *,
    q: str,
    category: str | None = None,
    trip_id: UUID | None = None,
    destination: str | None = None,
) -> list[PlaceSearchResult]:
    if trip_id:
        trip = _get_trip_for_user(db, user, trip_id)
        destination = destination or trip.destination_city

    query = _build_search_query(q, category=category, destination=destination)
    response = search_text(query)
    return [_normalize_place(place) for place in response.get("places", [])]


def get_normalized_place_details(external_place_id: str) -> PlaceDetailsResponse:
    payload = get_place_details(external_place_id)
    return _normalize_place_details(payload)


def search_trip_attractions(
    db: Session,
    user: User,
    trip_id: UUID,
    *,
    q: str | None = None,
    category: str | None = None,
) -> list[PlaceSearchResult]:
    trip = _get_trip_for_user(db, user, trip_id)
    base_query = q.strip() if q else "tourist attractions"
    query = _build_search_query(base_query, category=category, destination=trip.destination_city)
    response = search_text(query)
    return [_normalize_place(place) for place in response.get("places", [])]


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


def attach_place_to_item(db: Session, user: User, item_id: UUID, external_place_id: str) -> ItineraryItem:
    item = _get_item_for_user(db, user, item_id)
    place = get_normalized_place_details(external_place_id)

    item.external_place_id = place.external_place_id
    item.place_name = place.name
    item.formatted_address = place.formatted_address
    item.latitude = place.latitude
    item.longitude = place.longitude
    item.place_types = place.types
    item.primary_type = place.primary_type
    item.place_rating = place.rating
    item.google_maps_uri = place.google_maps_uri

    db.commit()
    db.refresh(item)
    return item


def clear_place_from_item(db: Session, user: User, item_id: UUID) -> ItineraryItem:
    item = _get_item_for_user(db, user, item_id)
    item.external_place_id = None
    item.formatted_address = None
    item.latitude = None
    item.longitude = None
    item.place_types = None
    item.primary_type = None
    item.place_rating = None
    item.google_maps_uri = None
    db.commit()
    db.refresh(item)
    return item
