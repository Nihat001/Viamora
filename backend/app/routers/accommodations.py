from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.accommodation import AccommodationDetailsResponse
from app.services.accommodation_service import get_accommodation_details

router = APIRouter()


@router.get("/{accommodation_id}", response_model=AccommodationDetailsResponse)
def get_accommodation_details_endpoint(
    accommodation_id: str,
    trip_id: UUID | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AccommodationDetailsResponse:
    return get_accommodation_details(
        db,
        current_user,
        accommodation_id,
        trip_id=trip_id,
    )
