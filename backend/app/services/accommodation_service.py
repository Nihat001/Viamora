from __future__ import annotations

from datetime import date
from decimal import Decimal
from hashlib import sha256
from random import Random
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.trip import Trip
from app.models.user import User
from app.schemas.accommodation import (
    AccommodationDetailsResponse,
    AccommodationSearchResult,
    SelectedAccommodationResponse,
)
from app.schemas.trip import TripResponse
from app.services.amadeus_hotels_service import (
    get_hotel_offer_details,
    is_amadeus_configured,
    search_hotel_offers,
)
from app.services.preference_service import get_preference
from app.services.trip_service import get_trip, get_trip_planner

MOCK_HOTEL_TEMPLATES = [
    {
        "name_suffix": "Central Suites",
        "address_suffix": "City Center",
        "nightly_price": Decimal("118"),
        "rating": Decimal("4.5"),
        "amenities": ["wifi", "breakfast", "walkable center"],
        "distance_km": Decimal("0.9"),
    },
    {
        "name_suffix": "Riverside Hotel",
        "address_suffix": "Riverfront",
        "nightly_price": Decimal("146"),
        "rating": Decimal("4.3"),
        "amenities": ["wifi", "river view", "breakfast"],
        "distance_km": Decimal("1.8"),
    },
    {
        "name_suffix": "Old Town Inn",
        "address_suffix": "Historic District",
        "nightly_price": Decimal("104"),
        "rating": Decimal("4.1"),
        "amenities": ["wifi", "historic area", "late check-in"],
        "distance_km": Decimal("1.3"),
    },
    {
        "name_suffix": "Transit Lodge",
        "address_suffix": "Station Quarter",
        "nightly_price": Decimal("86"),
        "rating": Decimal("3.9"),
        "amenities": ["wifi", "transit nearby", "self check-in"],
        "distance_km": Decimal("3.4"),
    },
    {
        "name_suffix": "Garden Stay",
        "address_suffix": "Parkside Avenue",
        "nightly_price": Decimal("132"),
        "rating": Decimal("4.4"),
        "amenities": ["wifi", "quiet rooms", "garden terrace"],
        "distance_km": Decimal("2.4"),
    },
    {
        "name_suffix": "Budget Rooms",
        "address_suffix": "North District",
        "nightly_price": Decimal("72"),
        "rating": Decimal("3.7"),
        "amenities": ["wifi", "budget stay", "24h reception"],
        "distance_km": Decimal("4.8"),
    },
]


def _to_decimal(value) -> Decimal | None:
    if value is None or value == "":
        return None
    return Decimal(str(value))


def _stay_nights(trip: Trip) -> int:
    return max((trip.end_date - trip.start_date).days, 1)


def _get_trip_for_user(db: Session, user: User, trip_id: UUID) -> Trip:
    return get_trip(db, user, trip_id)


def _planned_coordinate_anchor(trip: Trip) -> tuple[Decimal, Decimal] | None:
    coords = [
        (item.latitude, item.longitude)
        for day in trip.trip_days
        for item in day.itinerary_items
        if item.latitude is not None and item.longitude is not None
    ]
    if not coords:
        return None
    latitudes = [coord[0] for coord in coords]
    longitudes = [coord[1] for coord in coords]
    return (
        sum(latitudes, Decimal("0")) / Decimal(len(latitudes)),
        sum(longitudes, Decimal("0")) / Decimal(len(longitudes)),
    )


def _fallback_anchor_for_destination(destination_city: str) -> tuple[Decimal, Decimal]:
    digest = sha256(destination_city.encode("utf-8")).digest()
    seed_lat = Decimal(int.from_bytes(digest[:2], "big") % 4000) / Decimal("1000")
    seed_lon = Decimal(int.from_bytes(digest[2:4], "big") % 4000) / Decimal("1000")
    return Decimal("46.000000") + seed_lat, Decimal("7.000000") + seed_lon


def _distance_km(from_lat: Decimal, from_lon: Decimal, to_lat: Decimal, to_lon: Decimal) -> Decimal:
    lat_delta = (from_lat - to_lat) * Decimal("111")
    lon_delta = (from_lon - to_lon) * Decimal("85")
    distance = (lat_delta * lat_delta + lon_delta * lon_delta).sqrt()
    return distance.quantize(Decimal("0.1"))


def _budget_reference(trip: Trip, user: User, db: Session) -> Decimal | None:
    if trip.total_budget is not None:
        return (trip.total_budget * Decimal("0.45")).quantize(Decimal("0.01"))
    preference = get_preference(db, user)
    if preference.budget_max is not None:
        return (preference.budget_max * Decimal("0.45")).quantize(Decimal("0.01"))
    return None


def _budget_fit_label(price_total: Decimal | None, reference: Decimal | None) -> tuple[Decimal, str | None]:
    if price_total is None:
        return Decimal("6"), "price flexible"
    if reference is None:
        if price_total <= Decimal("120"):
            return Decimal("18"), "budget-friendly"
        if price_total <= Decimal("220"):
            return Decimal("14"), "moderately priced"
        return Decimal("10"), "higher priced"
    if price_total <= reference * Decimal("0.75"):
        return Decimal("24"), "budget-friendly"
    if price_total <= reference:
        return Decimal("20"), "within stay target"
    if price_total <= reference * Decimal("1.2"):
        return Decimal("13"), "slightly above target"
    return Decimal("7"), "premium stretch"


def _location_fit_label(distance_km: Decimal | None) -> tuple[Decimal, str | None]:
    if distance_km is None:
        return Decimal("8"), "location available"
    if distance_km <= Decimal("1.0"):
        return Decimal("24"), "central"
    if distance_km <= Decimal("3.0"):
        return Decimal("18"), "convenient"
    if distance_km <= Decimal("6.0"):
        return Decimal("12"), "moderate transfer"
    return Decimal("6"), "farther out"


def _rating_points(rating: Decimal | None) -> tuple[Decimal, str | None]:
    if rating is None:
        return Decimal("8"), "rating unavailable"
    if rating >= Decimal("4.6"):
        return Decimal("20"), "highly rated"
    if rating >= Decimal("4.2"):
        return Decimal("17"), "well rated"
    if rating >= Decimal("3.8"):
        return Decimal("13"), "solid rating"
    return Decimal("9"), "basic rating"


def _amenity_points(amenities: list[str]) -> tuple[Decimal, list[str]]:
    normalized = [amenity.lower() for amenity in amenities]
    score = Decimal("0")
    tags: list[str] = []
    for amenity, points, tag in [
        ("breakfast", Decimal("4"), "breakfast"),
        ("wifi", Decimal("4"), "wifi"),
        ("walkable", Decimal("5"), "walkable"),
        ("transit", Decimal("4"), "transit nearby"),
        ("parking", Decimal("3"), "parking"),
        ("quiet", Decimal("3"), "quiet stay"),
    ]:
        if any(amenity in value for value in normalized):
            score += points
            tags.append(tag)
    return score, tags[:3]


def _comparison_summary(
    *,
    budget_label: str | None,
    location_label: str | None,
    rating_label: str | None,
    amenity_tags: list[str],
) -> str:
    reasons: list[str] = []
    if location_label in {"central", "convenient"}:
        reasons.append(location_label)
    if budget_label in {"budget-friendly", "within stay target"}:
        reasons.append(budget_label)
    if rating_label in {"highly rated", "well rated"}:
        reasons.append(rating_label)
    reasons.extend(tag for tag in amenity_tags if tag not in reasons)
    if not reasons:
        return "Useful stay option for this trip."
    return "Useful because it is " + ", ".join(reasons[:3]) + "."


def _compose_price_label(total: Decimal | None, currency: str | None, nights: int) -> str | None:
    if total is None:
        return "Price unavailable"
    currency_label = currency or "USD"
    return f"{currency_label} {total} total for {nights} night{'s' if nights != 1 else ''}"


def _normalize_search_result(
    *,
    trip: Trip,
    stay_budget_reference: Decimal | None,
    external_id: str,
    name: str,
    address: str | None,
    latitude: Decimal | None,
    longitude: Decimal | None,
    rating: Decimal | None,
    price_total: Decimal | None,
    price_currency: str | None,
    amenities: list[str],
    provider: str,
) -> AccommodationSearchResult:
    anchor = _planned_coordinate_anchor(trip) or _fallback_anchor_for_destination(trip.destination_city)
    location_distance = None
    if latitude is not None and longitude is not None:
        location_distance = _distance_km(anchor[0], anchor[1], latitude, longitude)

    budget_points, budget_label = _budget_fit_label(price_total, stay_budget_reference)
    location_points, location_label = _location_fit_label(location_distance)
    rating_points, rating_label = _rating_points(rating)
    amenity_points, amenity_tags = _amenity_points(amenities)
    total_score = budget_points + location_points + rating_points + amenity_points
    stay_tags = [tag for tag in [budget_label, location_label, rating_label] if tag and "unavailable" not in tag]
    stay_tags.extend(tag for tag in amenity_tags if tag not in stay_tags)

    return AccommodationSearchResult(
        external_accommodation_id=external_id,
        name=name,
        address=address,
        latitude=latitude,
        longitude=longitude,
        rating=rating,
        estimated_price_total=price_total,
        price_currency=price_currency,
        price_label=_compose_price_label(price_total, price_currency, _stay_nights(trip)),
        amenity_summary=amenities[:4],
        provider=provider,
        budget_fit_label=budget_label,
        location_fit_label=location_label,
        stay_tags=stay_tags[:4],
        comparison_score=total_score,
        comparison_summary=_comparison_summary(
            budget_label=budget_label,
            location_label=location_label,
            rating_label=rating_label,
            amenity_tags=amenity_tags,
        ),
    )


def _mock_seed(trip: Trip) -> int:
    digest = sha256(
        f"{trip.destination_city}:{trip.start_date.isoformat()}:{trip.end_date.isoformat()}".encode("utf-8")
    ).digest()
    return int.from_bytes(digest[:8], "big")


def _mock_base_coordinates(trip: Trip) -> tuple[Decimal, Decimal]:
    return _planned_coordinate_anchor(trip) or _fallback_anchor_for_destination(trip.destination_city)


def _generate_mock_accommodations(trip: Trip, *, limit: int) -> list[dict]:
    random = Random(_mock_seed(trip))
    base_lat, base_lon = _mock_base_coordinates(trip)
    nights = _stay_nights(trip)
    generated: list[dict] = []

    for index, template in enumerate(MOCK_HOTEL_TEMPLATES[:limit], start=1):
        lat_offset = Decimal(str(round(random.uniform(-0.03, 0.03), 6)))
        lon_offset = Decimal(str(round(random.uniform(-0.03, 0.03), 6)))
        price_total = (template["nightly_price"] * Decimal(nights)).quantize(Decimal("0.01"))
        generated.append(
            {
                "external_id": f"mock:{trip.destination_city.lower().replace(' ', '-')}-{index}",
                "name": f"{trip.destination_city} {template['name_suffix']}",
                "address": f"{index * 18} {template['address_suffix']}, {trip.destination_city}",
                "latitude": (base_lat + lat_offset).quantize(Decimal("0.000001")),
                "longitude": (base_lon + lon_offset).quantize(Decimal("0.000001")),
                "rating": template["rating"],
                "price_total": price_total,
                "price_currency": "USD",
                "amenities": template["amenities"],
                "provider": "mock-preview",
            }
        )

    return generated


def _normalize_amadeus_offer(
    offer: dict,
    *,
    trip: Trip,
    stay_budget_reference: Decimal | None,
) -> AccommodationSearchResult:
    hotel = offer.get("hotel") or {}
    hotel_offers = offer.get("offers") or []
    best_offer = hotel_offers[0] if hotel_offers else {}
    price = best_offer.get("price") or {}
    address_data = hotel.get("address") or {}
    address_lines = address_data.get("lines") or []
    address = ", ".join([*address_lines, address_data.get("cityName") or trip.destination_city, address_data.get("countryCode") or ""])
    return _normalize_search_result(
        trip=trip,
        stay_budget_reference=stay_budget_reference,
        external_id=hotel.get("hotelId") or "",
        name=hotel.get("name") or "Unnamed hotel",
        address=address.strip(", ") or None,
        latitude=_to_decimal(hotel.get("latitude")),
        longitude=_to_decimal(hotel.get("longitude")),
        rating=_to_decimal(hotel.get("rating")),
        price_total=_to_decimal(price.get("total")),
        price_currency=price.get("currency"),
        amenities=hotel.get("amenities") or [],
        provider="amadeus",
    )


def _search_provider_accommodations(db: Session, user: User, trip: Trip, *, limit: int) -> list[AccommodationSearchResult]:
    stay_budget_reference = _budget_reference(trip, user, db)
    if is_amadeus_configured():
        try:
            offers = search_hotel_offers(
                trip.destination_city,
                check_in_date=trip.start_date.isoformat(),
                check_out_date=trip.end_date.isoformat(),
                limit=limit,
            )
            if offers:
                return [
                    _normalize_amadeus_offer(
                        offer,
                        trip=trip,
                        stay_budget_reference=stay_budget_reference,
                    )
                    for offer in offers[:limit]
                ]
        except HTTPException:
            pass

    return [
        _normalize_search_result(
            trip=trip,
            stay_budget_reference=stay_budget_reference,
            external_id=entry["external_id"],
            name=entry["name"],
            address=entry["address"],
            latitude=entry["latitude"],
            longitude=entry["longitude"],
            rating=entry["rating"],
            price_total=entry["price_total"],
            price_currency=entry["price_currency"],
            amenities=entry["amenities"],
            provider=entry["provider"],
        )
        for entry in _generate_mock_accommodations(trip, limit=limit)
    ]


def list_trip_accommodations(
    db: Session,
    user: User,
    trip_id: UUID,
    *,
    budget_max: Decimal | None = None,
    min_rating: Decimal | None = None,
    limit: int = 8,
) -> list[AccommodationSearchResult]:
    trip = _get_trip_for_user(db, user, trip_id)
    results = _search_provider_accommodations(db, user, trip, limit=limit)

    filtered: list[AccommodationSearchResult] = []
    for result in results:
        if budget_max is not None and result.estimated_price_total is not None and result.estimated_price_total > budget_max:
            continue
        if min_rating is not None and result.rating is not None and result.rating < min_rating:
            continue
        filtered.append(result)

    return sorted(
        filtered,
        key=lambda result: (
            -(result.comparison_score or Decimal("0")),
            -(result.rating or Decimal("0")),
            result.estimated_price_total or Decimal("999999"),
            result.name.lower(),
        ),
    )


def _mock_details(trip: Trip, accommodation_id: str, *, db: Session, user: User) -> AccommodationDetailsResponse:
    result = next(
        (
            item
            for item in list_trip_accommodations(db, user, trip.id, limit=6)
            if item.external_accommodation_id == accommodation_id
        ),
        None,
    )
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Accommodation not found.")
    return AccommodationDetailsResponse(
        **result.model_dump(),
        details_summary=f"{result.name} is a practical stay option for {trip.destination_city} with easy planner integration.",
        stay_nights=_stay_nights(trip),
        check_in_date=trip.start_date,
        check_out_date=trip.end_date,
    )


def get_accommodation_details(
    db: Session,
    user: User,
    accommodation_id: str,
    *,
    trip_id: UUID | None = None,
) -> AccommodationDetailsResponse:
    if trip_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="trip_id is required for accommodation detail lookup.",
        )

    trip = _get_trip_for_user(db, user, trip_id)
    if accommodation_id.startswith("mock:") or not is_amadeus_configured():
        return _mock_details(trip, accommodation_id, db=db, user=user)

    offer = get_hotel_offer_details(
        accommodation_id,
        check_in_date=trip.start_date.isoformat(),
        check_out_date=trip.end_date.isoformat(),
    )
    stay_budget_reference = _budget_reference(trip, user, db)
    normalized = _normalize_amadeus_offer(
        offer,
        trip=trip,
        stay_budget_reference=stay_budget_reference,
    )
    return AccommodationDetailsResponse(
        **normalized.model_dump(),
        details_summary=f"{normalized.name} fits the trip context for {trip.destination_city} and can be attached as your selected stay.",
        stay_nights=_stay_nights(trip),
        check_in_date=trip.start_date,
        check_out_date=trip.end_date,
    )


def _selected_accommodation_from_trip(trip: Trip) -> SelectedAccommodationResponse | None:
    if not trip.accommodation_external_id:
        return None
    nights = max((trip.end_date - trip.start_date).days, 1)
    return SelectedAccommodationResponse(
        external_accommodation_id=trip.accommodation_external_id,
        name=trip.accommodation_name or "Selected accommodation",
        address=trip.accommodation_address,
        latitude=trip.accommodation_latitude,
        longitude=trip.accommodation_longitude,
        rating=trip.accommodation_rating,
        estimated_price_total=trip.accommodation_price_total,
        price_currency=trip.accommodation_price_currency,
        price_label=_compose_price_label(
            trip.accommodation_price_total,
            trip.accommodation_price_currency,
            nights,
        ),
        amenity_summary=trip.accommodation_amenities or [],
        provider=trip.accommodation_provider or "manual",
        budget_fit_label=None,
        location_fit_label=None,
        stay_tags=[],
        comparison_score=None,
        comparison_summary=trip.accommodation_summary,
    )


def attach_trip_accommodation(
    db: Session,
    user: User,
    trip_id: UUID,
    accommodation_id: str,
) -> TripResponse:
    trip = _get_trip_for_user(db, user, trip_id)
    details = get_accommodation_details(db, user, accommodation_id, trip_id=trip_id)

    trip.accommodation_external_id = details.external_accommodation_id
    trip.accommodation_name = details.name
    trip.accommodation_address = details.address
    trip.accommodation_latitude = details.latitude
    trip.accommodation_longitude = details.longitude
    trip.accommodation_rating = details.rating
    trip.accommodation_price_total = details.estimated_price_total
    trip.accommodation_price_currency = details.price_currency
    trip.accommodation_provider = details.provider
    trip.accommodation_amenities = details.amenity_summary
    trip.accommodation_summary = details.comparison_summary or details.details_summary

    db.commit()
    return get_trip_planner(db, user, trip_id)


def clear_trip_accommodation(db: Session, user: User, trip_id: UUID) -> TripResponse:
    trip = _get_trip_for_user(db, user, trip_id)
    trip.accommodation_external_id = None
    trip.accommodation_name = None
    trip.accommodation_address = None
    trip.accommodation_latitude = None
    trip.accommodation_longitude = None
    trip.accommodation_rating = None
    trip.accommodation_price_total = None
    trip.accommodation_price_currency = None
    trip.accommodation_provider = None
    trip.accommodation_amenities = None
    trip.accommodation_summary = None
    db.commit()
    return get_trip_planner(db, user, trip_id)


def build_selected_accommodation(trip: Trip) -> SelectedAccommodationResponse | None:
    return _selected_accommodation_from_trip(trip)
