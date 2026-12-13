"""Participant join and session-token endpoints."""

from __future__ import annotations

import re
from datetime import timedelta
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.common import (
    SESSION_COOKIE_NAME,
    get_current_session,
    hash_session_token,
    new_session_token,
)
from app.database.database import get_db
from app.database.models import ParticipantSession, User, utc_now_naive
from app.security.rate_limit import client_ip

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


class JoinRequest(BaseModel):
    username: str

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        username = value.strip()
        if not 2 <= len(username) <= 32 or re.fullmatch(r"[A-Za-z0-9_-]+", username) is None:
            raise ValueError("Use 2–32 letters, numbers, underscores, or hyphens for your username.")
        return username


@router.post("/join", status_code=201)
async def join(
    body: JoinRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    settings = request.app.state.settings
    allowed, retry_after = await request.app.state.rate_limiter.admit(
        {f"ip:{client_ip(request.client.host if request.client else None)}": settings.rate_limit_per_ip},
        settings.rate_limit_window_seconds,
    )
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Join request limit reached. Please try again shortly.",
            headers={"Retry-After": str(retry_after)},
        )

    normalized = body.username.casefold()
    user = db.scalar(select(User).where(User.normalized_username == normalized))
    if user is None:
        user = User(username=body.username, normalized_username=normalized)
        db.add(user)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(status_code=409, detail="That username was just claimed. Please retry.") from exc
        db.refresh(user)

    token = new_session_token()
    session_id = str(uuid4())
    sandbox = request.app.state.sandbox_manager.create(session_id)
    now = utc_now_naive()
    participant_session = ParticipantSession(
        id=session_id,
        user_id=user.id,
        token_hash=hash_session_token(token),
        sandbox_id=sandbox.sandbox_id,
        created_at=now,
        expires_at=now + timedelta(seconds=settings.session_ttl_seconds),
        is_active=True,
    )
    db.add(participant_session)
    db.commit()

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        path="/api",
        max_age=settings.session_ttl_seconds,
    )
    return {
        "session_id": participant_session.id,
        "username": user.username,
        "session_token": token,
        "expires_at": participant_session.expires_at.isoformat() + "Z",
    }


@router.get("/me")
def current_user(participant_session: ParticipantSession = Depends(get_current_session)) -> dict[str, str]:
    return {
        "session_id": participant_session.id,
        "username": participant_session.user.username,
        "expires_at": participant_session.expires_at.isoformat() + "Z",
    }


@router.post("/leave", status_code=204)
def leave(
    response: Response,
    participant_session: ParticipantSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> None:
    participant_session.is_active = False
    db.commit()
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/api", httponly=True, samesite="lax")
