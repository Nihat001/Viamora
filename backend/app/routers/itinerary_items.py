from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.itinerary import ItineraryItemResponse, ItineraryItemUpdate
from app.schemas.place import AttachPlaceRequest
from app.services.itinerary_service import delete_item, get_item, update_item
from app.services.place_service import attach_place_to_item, clear_place_from_item

router = APIRouter()


@router.get("/{item_id}", response_model=ItineraryItemResponse)
def get_itinerary_item_endpoint(
    item_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ItineraryItemResponse:
    return get_item(db, current_user, item_id)


@router.put("/{item_id}", response_model=ItineraryItemResponse)
def update_itinerary_item_endpoint(
    item_id: UUID,
    payload: ItineraryItemUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ItineraryItemResponse:
    return update_item(db, current_user, item_id, payload)


@router.post("/{item_id}/place", response_model=ItineraryItemResponse)
def attach_place_to_item_endpoint(
    item_id: UUID,
    payload: AttachPlaceRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ItineraryItemResponse:
    return attach_place_to_item(db, current_user, item_id, payload.external_place_id)


@router.delete("/{item_id}/place", response_model=ItineraryItemResponse)
def clear_place_from_item_endpoint(
    item_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ItineraryItemResponse:
    return clear_place_from_item(db, current_user, item_id)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_itinerary_item_endpoint(
    item_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    delete_item(db, current_user, item_id)
