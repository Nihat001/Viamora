from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.chat import (
    ChatMessageCreate,
    ChatSessionCreate,
    ChatSessionResponse,
    ChatTurnResponse,
)
from app.services.chat_service import create_or_reuse_session, get_session, process_message

router = APIRouter()


@router.post("/sessions", response_model=ChatSessionResponse, status_code=status.HTTP_201_CREATED)
def create_chat_session_endpoint(
    payload: ChatSessionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChatSessionResponse:
    return create_or_reuse_session(
        db,
        current_user,
        trip_id=payload.trip_id,
        reuse_existing=payload.reuse_existing,
    )


@router.get("/sessions/{session_id}", response_model=ChatSessionResponse)
def get_chat_session_endpoint(
    session_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChatSessionResponse:
    return get_session(db, current_user, session_id)


@router.post("/sessions/{session_id}/messages", response_model=ChatTurnResponse)
def create_chat_message_endpoint(
    session_id: UUID,
    payload: ChatMessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChatTurnResponse:
    return process_message(db, current_user, session_id, payload)
