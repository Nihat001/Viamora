from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, selectinload

from app.models.chat import ChatMessage, ChatSession
from app.models.user import User
from app.schemas.chat import ChatMessageCreate, ChatTurnResponse
from app.services.chat_tools_service import (
    build_chat_system_prompt,
    execute_chat_tool,
    get_tool_definitions,
)
from app.services.gemini_responses_service import (
    create_gemini_response,
    extract_function_calls,
    extract_model_content,
    extract_output_text,
)
from app.services.trip_service import get_trip_planner


def _get_session(db: Session, user: User, session_id: UUID) -> ChatSession:
    session = (
        db.query(ChatSession)
        .options(selectinload(ChatSession.messages))
        .filter(ChatSession.id == session_id, ChatSession.user_id == user.id)
        .first()
    )
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat session not found.")
    return session


def create_or_reuse_session(
    db: Session,
    user: User,
    *,
    trip_id: UUID | None,
    reuse_existing: bool,
) -> ChatSession:
    if trip_id is not None:
        get_trip_planner(db, user, trip_id)

    if reuse_existing:
        existing = (
            db.query(ChatSession)
            .options(selectinload(ChatSession.messages))
            .filter(ChatSession.user_id == user.id, ChatSession.trip_id == trip_id)
            .order_by(ChatSession.updated_at.desc(), ChatSession.created_at.desc())
            .first()
        )
        if existing is not None:
            return existing

    session = ChatSession(user_id=user.id, trip_id=trip_id)
    db.add(session)
    db.commit()
    db.refresh(session)
    return _get_session(db, user, session.id)


def get_session(db: Session, user: User, session_id: UUID) -> ChatSession:
    return _get_session(db, user, session_id)


def _session_input_items(db: Session, user: User, session: ChatSession) -> list[dict]:
    items: list[dict] = []
    for message in session.messages[-12:]:
        items.append(
            {
                "role": "model" if message.sender_type == "assistant" else "user",
                "parts": [{"text": message.content}],
            }
        )
    return items


def _record_message(db: Session, session: ChatSession, *, sender_type: str, content: str) -> ChatMessage:
    message = ChatMessage(session_id=session.id, sender_type=sender_type, content=content.strip())
    session.updated_at = datetime.now(timezone.utc)
    db.add(message)
    db.commit()
    db.refresh(message)
    db.refresh(session)
    return message


def process_message(
    db: Session,
    user: User,
    session_id: UUID,
    payload: ChatMessageCreate,
) -> ChatTurnResponse:
    session = _get_session(db, user, session_id)
    user_message = _record_message(db, session, sender_type="user", content=payload.content)

    conversation = _session_input_items(db, user, session)
    planner = get_trip_planner(db, user, session.trip_id) if session.trip_id is not None else None
    system_instruction = build_chat_system_prompt(
        user,
        session,
        {
            "trip": {
                "id": str(planner.id),
                "title": planner.title,
                "destination_city": planner.destination_city,
                "start_date": planner.start_date.isoformat(),
                "end_date": planner.end_date.isoformat(),
            }
        }
        if planner is not None
        else None,
    )
    response = create_gemini_response(
        system_instruction=system_instruction,
        contents=conversation,
        tools=get_tool_definitions(),
    )

    latest_trip = None
    action_summaries: list[str] = []

    for _ in range(6):
        function_calls = extract_function_calls(response)
        if not function_calls:
            break

        model_content = extract_model_content(response)
        if model_content:
            conversation.append(model_content)

        function_response_parts: list[dict] = []
        for call in function_calls:
            try:
                result = execute_chat_tool(
                    db,
                    user,
                    session,
                    name=call["name"],
                    arguments=call["arguments"] or {},
                )
                if result.updated_trip is not None:
                    latest_trip = result.updated_trip
                if result.action_summary:
                    action_summaries.append(result.action_summary)
                output_payload = result.payload
            except HTTPException as exc:
                output_payload = {"error": exc.detail}
            except Exception as exc:  # pragma: no cover - defensive safety net
                output_payload = {"error": str(exc)}

            function_response_parts.append(
                {
                    "functionResponse": {
                        "name": call["name"],
                        "id": call["call_id"],
                        "response": output_payload,
                    }
                }
            )

        conversation.append(
            {
                "role": "user",
                "parts": function_response_parts,
            }
        )
        response = create_gemini_response(
            system_instruction=system_instruction,
            contents=conversation,
            tools=get_tool_definitions(),
        )

    assistant_text = extract_output_text(response) or "I could not complete that planner request clearly. Please try rephrasing it."
    assistant_message = _record_message(db, session, sender_type="assistant", content=assistant_text)

    return ChatTurnResponse(
        session_id=session.id,
        user_message=user_message,
        assistant_message=assistant_message,
        action_summaries=action_summaries,
        updated_trip=latest_trip,
    )
