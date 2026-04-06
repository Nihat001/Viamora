from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.trip import TripCreate, TripResponse, TripUpdate
from app.services.trip_service import (
    create_trip,
    delete_trip,
    get_trip,
    list_trips,
    update_trip,
)

router = APIRouter()


@router.post("", response_model=TripResponse, status_code=status.HTTP_201_CREATED)
def create_trip_endpoint(
    payload: TripCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TripResponse:
    return create_trip(db, current_user, payload)


@router.get("", response_model=list[TripResponse])
def list_trips_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[TripResponse]:
    return list_trips(db, current_user)


@router.get("/{trip_id}", response_model=TripResponse)
def get_trip_endpoint(
    trip_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TripResponse:
    return get_trip(db, current_user, trip_id)


@router.put("/{trip_id}", response_model=TripResponse)
def update_trip_endpoint(
    trip_id: UUID,
    payload: TripUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TripResponse:
    return update_trip(db, current_user, trip_id, payload)


@router.delete("/{trip_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_trip_endpoint(
    trip_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    delete_trip(db, current_user, trip_id)
