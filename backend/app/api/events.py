"""Persisted security-event history and session-scoped SSE stream."""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.common import event_as_dict, get_current_session
from app.database.database import get_db
from app.database.models import ParticipantSession, SecurityEvent

router = APIRouter(prefix="/api/events", tags=["events"])


@router.get("/stream")
async def stream_events(
    request: Request,
    db: Session = Depends(get_db),
    participant_session: ParticipantSession = Depends(get_current_session),
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
    after_id: int | None = Query(default=None, ge=0),
    limit: int | None = Query(default=None, ge=1, le=100),
) -> StreamingResponse:
    if last_event_id and last_event_id.isdigit():
        cursor = int(last_event_id)
    elif after_id is not None:
        cursor = after_id
    else:
        latest_id = db.scalar(select(func.max(SecurityEvent.id)).where(SecurityEvent.session_id == participant_session.id)) or 0
        cursor = max(0, latest_id - 50)

    async def event_stream():
        nonlocal cursor
        emitted = 0
        while not await request.is_disconnected():
            rows = db.scalars(
                select(SecurityEvent)
                .where(
                    SecurityEvent.session_id == participant_session.id,
                    SecurityEvent.id > cursor,
                )
                .order_by(SecurityEvent.id)
                .limit(100)
            ).all()
            if rows:
                for event in rows:
                    cursor = event.id
                    emitted += 1
                    yield (
                        f"id: {event.id}\n"
                        "event: security_event\n"
                        f"data: {json.dumps(event_as_dict(event), separators=(',', ':'))}\n\n"
                    )
                    if limit is not None and emitted >= limit:
                        return
            else:
                yield ": keep-alive\n\n"
                await asyncio.sleep(0.5)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
