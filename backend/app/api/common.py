"""Shared session authentication and audit event helpers."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timezone

from fastapi import Cookie, Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.database.models import ParticipantSession, SecurityEvent

SESSION_COOKIE_NAME = "agentshield_session"


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def get_current_session(
    request: Request,
    db: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
    session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
) -> ParticipantSession:
    bearer_token = None
    if authorization:
        scheme, _, value = authorization.partition(" ")
        if scheme.casefold() == "bearer" and value.strip():
            bearer_token = value.strip()
    token = bearer_token or session_cookie
    if not token:
        raise HTTPException(status_code=401, detail="Join with a username to start a session.", headers={"WWW-Authenticate": "Bearer"})

    participant_session = db.scalar(
        select(ParticipantSession).where(ParticipantSession.token_hash == hash_session_token(token))
    )
    if participant_session is None or not participant_session.is_active:
        raise HTTPException(status_code=401, detail="Session token is invalid or has expired.", headers={"WWW-Authenticate": "Bearer"})
    if participant_session.expires_at <= datetime.now(timezone.utc).replace(tzinfo=None):
        participant_session.is_active = False
        db.commit()
        raise HTTPException(status_code=401, detail="Session token is invalid or has expired.", headers={"WWW-Authenticate": "Bearer"})
    request.state.participant_session = participant_session
    return participant_session


def record_event(
    db: Session,
    *,
    session_id: str,
    event_type: str,
    run_id: str | None = None,
    tool_name: str | None = None,
    authorization_decision: str | None = None,
    reason: str | None = None,
    execution_result: str | None = None,
    provider: str | None = None,
    demo_id: str | None = None,
    challenge_id: str | None = None,
) -> SecurityEvent:
    event = SecurityEvent(
        session_id=session_id,
        run_id=run_id,
        demo_id=demo_id,
        challenge_id=challenge_id,
        event_type=event_type,
        tool_name=tool_name,
        authorization_decision=authorization_decision,
        reason=reason,
        execution_result=execution_result,
        provider=provider,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


def event_as_dict(event: SecurityEvent) -> dict[str, object]:
    timestamp = event.timestamp.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")
    return {
        "id": event.id,
        "timestamp": timestamp,
        "session_id": event.session_id,
        "run_id": event.run_id,
        "demo_id": event.demo_id,
        "challenge_id": event.challenge_id,
        "event_type": event.event_type,
        "tool_name": event.tool_name,
        "authorization_decision": event.authorization_decision,
        "reason": event.reason,
        "execution_result": event.execution_result,
        "provider": event.provider,
    }
