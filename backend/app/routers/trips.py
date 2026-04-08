from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.accommodation import (
    AccommodationSearchResult,
    TripAccommodationSelectionRequest,
)
from app.schemas.itinerary import ItineraryItemCreate, ItineraryItemResponse, ItineraryReorderRequest
from app.schemas.place import PlaceSearchResult
from app.schemas.replanning import (
    ReplanningApplyRequest,
    ReplanningApplyResponse,
    ReplanningPreviewResponse,
)
from app.schemas.recommendation import RecommendationListResponse
from app.schemas.trip import (
    TripCreate,
    TripDayResponse,
    TripResponse,
    TripSummaryResponse,
    TripUpdate,
)
from app.schemas.weather import TripWeatherResponse
from app.services.itinerary_service import create_day_item, list_day_items
from app.services.accommodation_service import (
    attach_trip_accommodation,
    clear_trip_accommodation,
    list_trip_accommodations,
)
from app.services.place_service import search_trip_attractions
from app.services.replanning_service import apply_replanning_suggestion, get_replanning_preview
from app.services.recommendation_service import get_trip_recommendations
from app.services.trip_service import (
    create_trip,
    delete_trip,
    get_trip_planner,
    get_trip_weather,
    list_trip_days,
    list_trips,
    reorder_trip_day_items,
    update_trip,
)

router = APIRouter()


@router.post("", response_model=TripResponse, status_code=status.HTTP_201_CREATED)
def create_trip_endpoint(
    payload: TripCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TripResponse:
    trip = create_trip(db, current_user, payload)
    return get_trip_planner(db, current_user, trip.id)


@router.get("", response_model=list[TripSummaryResponse])
def list_trips_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[TripSummaryResponse]:
    return list_trips(db, current_user)


@router.get("/{trip_id}", response_model=TripResponse)
def get_trip_endpoint(
    trip_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TripResponse:
    return get_trip_planner(db, current_user, trip_id)


@router.get("/{trip_id}/weather", response_model=TripWeatherResponse)
def get_trip_weather_endpoint(
    trip_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TripWeatherResponse:
    return get_trip_weather(db, current_user, trip_id)


@router.get("/{trip_id}/recommendations", response_model=RecommendationListResponse)
def get_trip_recommendations_endpoint(
    trip_id: UUID,
    category: str | None = None,
    day: int | None = Query(default=None, ge=1),
    limit: int = Query(default=8, ge=1, le=15),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RecommendationListResponse:
    return get_trip_recommendations(
        db,
        current_user,
        trip_id,
        category=category,
        day=day,
        limit=limit,
    )


@router.get("/{trip_id}/accommodations", response_model=list[AccommodationSearchResult])
def list_trip_accommodations_endpoint(
    trip_id: UUID,
    budget_max: Decimal | None = Query(default=None, ge=0),
    min_rating: Decimal | None = Query(default=None, ge=0, le=5),
    limit: int = Query(default=8, ge=1, le=12),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[AccommodationSearchResult]:
    return list_trip_accommodations(
        db,
        current_user,
        trip_id,
        budget_max=budget_max,
        min_rating=min_rating,
        limit=limit,
    )


@router.post("/{trip_id}/accommodation", response_model=TripResponse)
def attach_trip_accommodation_endpoint(
    trip_id: UUID,
    payload: TripAccommodationSelectionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TripResponse:
    return attach_trip_accommodation(db, current_user, trip_id, payload.accommodation_id)


@router.delete("/{trip_id}/accommodation", response_model=TripResponse)
def clear_trip_accommodation_endpoint(
    trip_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TripResponse:
    return clear_trip_accommodation(db, current_user, trip_id)


@router.get("/{trip_id}/replanning-preview", response_model=ReplanningPreviewResponse)
def get_replanning_preview_endpoint(
    trip_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReplanningPreviewResponse:
    return get_replanning_preview(db, current_user, trip_id)


@router.post("/{trip_id}/replanning-apply", response_model=ReplanningApplyResponse)
def apply_replanning_suggestion_endpoint(
    trip_id: UUID,
    payload: ReplanningApplyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReplanningApplyResponse:
    return apply_replanning_suggestion(db, current_user, trip_id, payload.suggestion_id)


@router.get("/{trip_id}/days", response_model=list[TripDayResponse])
def list_trip_days_endpoint(
    trip_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[TripDayResponse]:
    return list_trip_days(db, current_user, trip_id)


@router.get("/{trip_id}/attractions", response_model=list[PlaceSearchResult])
def search_trip_attractions_endpoint(
    trip_id: UUID,
    q: str | None = None,
    type_: str | None = Query(default=None, alias="type"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PlaceSearchResult]:
    return search_trip_attractions(db, current_user, trip_id, q=q, category=type_)


@router.post(
    "/{trip_id}/days/{trip_day_id}/items",
    response_model=ItineraryItemResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_day_item_endpoint(
    trip_id: UUID,
    trip_day_id: UUID,
    payload: ItineraryItemCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ItineraryItemResponse:
    return create_day_item(db, current_user, trip_id, trip_day_id, payload)


@router.get(
    "/{trip_id}/days/{trip_day_id}/items",
    response_model=list[ItineraryItemResponse],
)
def list_day_items_endpoint(
    trip_id: UUID,
    trip_day_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ItineraryItemResponse]:
    return list_day_items(db, current_user, trip_id, trip_day_id)


@router.put("/{trip_id}/days/{trip_day_id}/reorder", response_model=TripDayResponse)
def reorder_trip_day_items_endpoint(
    trip_id: UUID,
    trip_day_id: UUID,
    payload: ItineraryReorderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TripDayResponse:
    return reorder_trip_day_items(db, current_user, trip_id, trip_day_id, payload)


@router.put("/{trip_id}", response_model=TripResponse)
def update_trip_endpoint(
    trip_id: UUID,
    payload: TripUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TripResponse:
    trip = update_trip(db, current_user, trip_id, payload)
    return get_trip_planner(db, current_user, trip.id)


@router.delete("/{trip_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_trip_endpoint(
    trip_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    delete_trip(db, current_user, trip_id)
