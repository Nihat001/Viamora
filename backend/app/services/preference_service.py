from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.preference import UserPreference
from app.models.user import User
from app.schemas.preference import PreferenceUpdate


def get_preference(db: Session, user: User) -> UserPreference:
    preference = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if preference is None:
        preference = UserPreference(user_id=user.id)
        db.add(preference)
        db.commit()
        db.refresh(preference)
    return preference


def update_preference(db: Session, user: User, payload: PreferenceUpdate) -> UserPreference:
    preference = get_preference(db, user)
    updates = payload.model_dump()

    if (
        updates["budget_min"] is not None
        and updates["budget_max"] is not None
        and updates["budget_max"] < updates["budget_min"]
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="budget_max must be greater than or equal to budget_min",
        )

    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip() or None
        setattr(preference, field, value)

    db.commit()
    db.refresh(preference)
    return preference
