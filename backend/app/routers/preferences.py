from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.preference import PreferenceResponse, PreferenceUpdate
from app.services.preference_service import get_preference, update_preference

router = APIRouter()


@router.get("/me", response_model=PreferenceResponse)
def read_my_preferences(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PreferenceResponse:
    return get_preference(db, current_user)


@router.put("/me", response_model=PreferenceResponse)
def update_my_preferences(
    payload: PreferenceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PreferenceResponse:
    return update_preference(db, current_user, payload)
