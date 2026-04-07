from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.place import PlaceDetailsResponse, PlaceSearchResult
from app.services.place_service import get_normalized_place_details, search_places

router = APIRouter()


@router.get("/search", response_model=list[PlaceSearchResult])
def search_places_endpoint(
    q: str = Query(..., min_length=2),
    type_: str | None = Query(default=None, alias="type"),
    trip_id: UUID | None = None,
    destination: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PlaceSearchResult]:
    return search_places(
        db,
        current_user,
        q=q,
        category=type_,
        trip_id=trip_id,
        destination=destination,
    )


@router.get("/{place_id}", response_model=PlaceDetailsResponse)
def get_place_details_endpoint(
    place_id: str,
    current_user: User = Depends(get_current_user),
) -> PlaceDetailsResponse:
    return get_normalized_place_details(place_id)
