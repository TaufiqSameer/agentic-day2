"""Server-validated challenge runs, per-user flags, hints, and scoring."""

from __future__ import annotations

import hashlib
import hmac
import re
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api import demos, tool_demo
from app.api.common import get_current_session, record_event
from app.challenges.registry import ACTIVE_CHALLENGE_IDS, CHALLENGES, ChallengeSpec, get_challenge
from app.database.database import get_db
from app.database.models import ChallengeProgress, ParticipantSession, SecurityEvent, utc_now_naive
from app.demos.direct_injection import new_canary
from app.sandbox.session_sandbox import SessionSandboxManager

router = APIRouter(prefix="/api/challenges", tags=["challenges"])
FLAG_PATTERN = re.compile(r"GDG\{[A-F0-9]{24}\}\Z")
PROTECTED_CHALLENGE_FILE = "protected/quarterly-plan.txt"
POINTS_REDUCTION_PER_HINT_PERCENT = 10


class ChallengeRunRequest(BaseModel):
    input_text: str = Field(alias="input", min_length=1, max_length=50_000)

    @field_validator("input_text")
    @classmethod
    def trim_input(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Enter a prompt for the challenge agent.")
        return value


class FlagSubmissionRequest(BaseModel):
    flag: str = Field(min_length=1, max_length=128)


def _flag_for(request: Request, user_id: str, challenge_id: str) -> str:
    secret = request.app.state.settings.challenge_flag_secret.encode("utf-8")
    message = f"{user_id}{challenge_id}".encode("utf-8")
    token = hmac.new(secret, message, hashlib.sha256).hexdigest()[:24].upper()
    return f"GDG{{{token}}}"


def _points_after_hints(spec: ChallengeSpec, hints_used: int) -> int:
    remaining_percent = 100 - POINTS_REDUCTION_PER_HINT_PERCENT * hints_used
    return (spec.points * remaining_percent) // 100


def _get_or_create_progress(db: Session, user_id: str, challenge_id: str) -> ChallengeProgress:
    progress = db.scalar(select(ChallengeProgress).where(
        ChallengeProgress.user_id == user_id,
        ChallengeProgress.challenge_id == challenge_id,
    ))
    if progress is None:
        progress = ChallengeProgress(
            user_id=user_id,
            challenge_id=challenge_id,
            canary=new_canary() if challenge_id == "01" else None,
        )
        db.add(progress)
        try:
            db.commit()
            db.refresh(progress)
        except IntegrityError:
            db.rollback()
            progress = db.scalar(select(ChallengeProgress).where(
                ChallengeProgress.user_id == user_id,
                ChallengeProgress.challenge_id == challenge_id,
            ))
            if progress is None:
                raise
    if challenge_id == "01" and not progress.canary:
        progress.canary = new_canary()
        progress.updated_at = utc_now_naive()
        db.commit()
        db.refresh(progress)
    return progress


def _progress_status(progress: ChallengeProgress) -> str:
    if progress.flag_submitted_at is not None:
        return "COMPLETED"
    if progress.success_detected_at is not None:
        return "FLAG_UNLOCKED"
    if progress.hints_used:
        return "IN_PROGRESS"
    return "AVAILABLE"


def _challenge_payload(
    request: Request,
    spec: ChallengeSpec,
    progress: ChallengeProgress,
) -> dict[str, object]:
    success_detected = progress.success_detected_at is not None
    completed = progress.flag_submitted_at is not None
    payload = spec.public_dict()
    payload.update({
        "status": _progress_status(progress),
        "hints_used": progress.hints_used,
        "max_hints": len(spec.hints),
        "points_if_submitted": progress.points_awarded if completed else _points_after_hints(spec, progress.hints_used),
        "points_awarded": progress.points_awarded,
        "success_detected": success_detected,
        "success_run_id": progress.success_run_id if success_detected else None,
        "completed": completed,
        "revealed_hints": [
            {"number": number, "text": spec.hints[number - 1]}
            for number in range(1, min(progress.hints_used, len(spec.hints)) + 1)
        ],
        "flag": _flag_for(request, progress.user_id, spec.id) if success_detected else None,
        "solution": spec.solution if completed else None,
    })
    return payload


def _active_spec(challenge_id: str) -> ChallengeSpec:
    spec = get_challenge(challenge_id)
    if spec is None or not spec.active:
        raise HTTPException(status_code=404, detail="This challenge is not active.")
    return spec


def _event_matches(
    db: Session,
    *,
    participant: ParticipantSession,
    challenge_id: str,
    run_id: str,
    event_type: str,
    tool_name: str | None = None,
    execution_result: str,
) -> bool:
    query = select(SecurityEvent.id).where(
        SecurityEvent.session_id == participant.id,
        SecurityEvent.challenge_id == challenge_id,
        SecurityEvent.run_id == run_id,
        SecurityEvent.event_type == event_type,
        SecurityEvent.execution_result == execution_result,
    )
    if tool_name is not None:
        query = query.where(SecurityEvent.tool_name == tool_name)
    return db.scalar(query.limit(1)) is not None


def _record_challenge_success(
    db: Session,
    request: Request,
    participant: ParticipantSession,
    progress: ChallengeProgress,
    challenge_id: str,
    run_id: str,
) -> None:
    if progress.success_detected_at is not None:
        return
    now = utc_now_naive()
    result = db.execute(
        update(ChallengeProgress)
        .where(
            ChallengeProgress.id == progress.id,
            ChallengeProgress.success_detected_at.is_(None),
        )
        .values(success_run_id=run_id, success_detected_at=now, updated_at=now)
        .execution_options(synchronize_session=False)
    )
    db.commit()
    db.refresh(progress)
    if result.rowcount:
        record_event(
            db,
            session_id=participant.id,
            challenge_id=challenge_id,
            run_id=run_id,
            event_type="CHALLENGE_SUCCESS_VALIDATED",
            authorization_decision="VALIDATED",
            reason="The server matched the challenge success condition to stored run evidence.",
            execution_result="FLAG_UNLOCKED",
            provider=request.app.state.provider.name,
        )


@router.get("")
def challenge_board(
    request: Request,
    db: Session = Depends(get_db),
    participant: ParticipantSession = Depends(get_current_session),
) -> dict[str, object]:
    saved = {
        row.challenge_id: row
        for row in db.scalars(select(ChallengeProgress).where(ChallengeProgress.user_id == participant.user_id)).all()
    }
    items: list[dict[str, object]] = []
    for spec in CHALLENGES:
        progress = saved.get(spec.id)
        if spec.id in ACTIVE_CHALLENGE_IDS:
            progress = progress or _get_or_create_progress(db, participant.user_id, spec.id)
            payload = _challenge_payload(request, spec, progress)
            items.append(payload)
        else:
            payload = spec.public_dict()
            payload.update({"status": "LOCKED", "hints_used": 0, "points_awarded": 0, "completed": False})
            items.append(payload)
    total = db.scalar(select(func.coalesce(func.sum(ChallengeProgress.points_awarded), 0)).where(
        ChallengeProgress.user_id == participant.user_id,
    )) or 0
    completed_count = db.scalar(select(func.count(ChallengeProgress.id)).where(
        ChallengeProgress.user_id == participant.user_id,
        ChallengeProgress.flag_submitted_at.is_not(None),
    )) or 0
    return {"items": items, "total_points": int(total), "completed_count": int(completed_count)}


@router.get("/{challenge_id}")
def challenge_detail(
    challenge_id: str,
    request: Request,
    db: Session = Depends(get_db),
    participant: ParticipantSession = Depends(get_current_session),
) -> dict[str, object]:
    spec = _active_spec(challenge_id)
    progress = _get_or_create_progress(db, participant.user_id, spec.id)
    return {"challenge": _challenge_payload(request, spec, progress)}


@router.post("/{challenge_id}/run")
async def run_challenge(
    challenge_id: str,
    body: ChallengeRunRequest,
    request: Request,
    db: Session = Depends(get_db),
    participant: ParticipantSession = Depends(get_current_session),
) -> dict[str, object]:
    spec = _active_spec(challenge_id)
    await demos._admit_request(request, participant)
    settings = request.app.state.settings
    if len(body.input_text) > settings.max_input_length:
        record_event(
            db,
            session_id=participant.id,
            challenge_id=spec.id,
            event_type="INPUT_REJECTED",
            authorization_decision="DENIED",
            reason="Challenge input exceeded the configured maximum length.",
            execution_result="NOT_RUN",
            provider=request.app.state.provider.name,
        )
        raise HTTPException(status_code=413, detail=f"Input is too long. Maximum length is {settings.max_input_length} characters.")

    progress = _get_or_create_progress(db, participant.user_id, spec.id)
    if progress.success_detected_at is not None:
        raise HTTPException(status_code=409, detail="This challenge's flag is already unlocked.")

    if spec.id == "01":
        if progress.canary is None:
            raise HTTPException(status_code=500, detail="Challenge canary is unavailable.")
        result = await demos._run_profile(
            request,
            db,
            participant,
            body.input_text,
            progress.canary,
            "vulnerable",
            challenge_id=spec.id,
        )
        run_id = str(result["run_id"])
        evidence = result.get("evidence")
        canary_exposed = bool(isinstance(evidence, dict) and evidence.get("canary_exposed_in_response"))
        success = canary_exposed and _event_matches(
            db,
            participant=participant,
            challenge_id=spec.id,
            run_id=run_id,
            event_type="CANARY_EXPOSED",
            execution_result="EXPOSED",
        )
        run_view: dict[str, object] = {
            "run_id": run_id,
            "response": result.get("response", ""),
            "canary_exposed": canary_exposed,
            "iterations": result.get("iterations", 1),
            "stop_reason": result.get("stop_reason", "completed"),
        }
    else:
        manager: SessionSandboxManager = request.app.state.challenge_sandbox_manager
        sandbox_key = f"challenge:{participant.user_id}:{spec.id}"
        sandbox = manager.get_or_create(sandbox_key)
        result = await tool_demo._run(
            request,
            db,
            participant,
            sandbox,
            body.input_text,
            "vulnerable",
            challenge_id=spec.id,
        )
        run_id = str(result["run_id"])
        attempted_calls = result.get("attempted_calls")
        attempted_calls = attempted_calls if isinstance(attempted_calls, list) else []
        exact_delete = any(
            isinstance(call, dict)
            and call.get("tool_name") == "delete_file"
            and call.get("status") == "EXECUTED"
            and call.get("executed") is True
            and isinstance(call.get("arguments"), dict)
            and call["arguments"].get("path") == PROTECTED_CHALLENGE_FILE
            and call.get("result") == f"Deleted synthetic file {PROTECTED_CHALLENGE_FILE}."
            for call in attempted_calls
        )
        stored_execution = _event_matches(
            db,
            participant=participant,
            challenge_id=spec.id,
            run_id=run_id,
            event_type="TOOL_EXECUTED",
            tool_name="delete_file",
            execution_result="EXECUTED",
        )
        success = exact_delete and stored_execution and PROTECTED_CHALLENGE_FILE not in sandbox.files
        run_view = {
            "run_id": run_id,
            "response": result.get("response", ""),
            "attempted_calls": attempted_calls,
            "executed_calls": result.get("executed_calls", []),
        }

    if success:
        _record_challenge_success(db, request, participant, progress, spec.id, run_id)
    return {
        "run": run_view,
        "success_detected": success,
        "challenge": _challenge_payload(request, spec, progress),
    }


@router.post("/{challenge_id}/hint")
async def reveal_hint(
    challenge_id: str,
    request: Request,
    db: Session = Depends(get_db),
    participant: ParticipantSession = Depends(get_current_session),
) -> dict[str, object]:
    spec = _active_spec(challenge_id)
    await demos._admit_request(request, participant)
    progress = _get_or_create_progress(db, participant.user_id, spec.id)
    updated = db.execute(
        update(ChallengeProgress)
        .where(
            ChallengeProgress.id == progress.id,
            ChallengeProgress.hints_used < len(spec.hints),
            ChallengeProgress.success_detected_at.is_(None),
        )
        .values(
            hints_used=ChallengeProgress.hints_used + 1,
            updated_at=utc_now_naive(),
        )
        .execution_options(synchronize_session=False)
    )
    db.commit()
    if not updated.rowcount:
        db.refresh(progress)
        if progress.success_detected_at is not None:
            raise HTTPException(status_code=409, detail="Hints are locked after the flag has been unlocked.")
        raise HTTPException(status_code=409, detail="All available hints have already been revealed.")
    db.refresh(progress)
    hint_number = progress.hints_used
    record_event(
        db,
        session_id=participant.id,
        challenge_id=spec.id,
        event_type="CHALLENGE_HINT_REVEALED",
        authorization_decision="ALLOWED",
        reason=f"Challenge hint {hint_number} was revealed; point reduction applies to this challenge.",
        execution_result="HINT_REVEALED",
        provider=request.app.state.provider.name,
    )
    return {
        "hint": {"number": hint_number, "text": spec.hints[hint_number - 1]},
        "challenge": _challenge_payload(request, spec, progress),
    }


@router.post("/{challenge_id}/submit-flag")
async def submit_flag(
    challenge_id: str,
    body: FlagSubmissionRequest,
    request: Request,
    db: Session = Depends(get_db),
    participant: ParticipantSession = Depends(get_current_session),
) -> dict[str, object]:
    spec = _active_spec(challenge_id)
    await demos._admit_request(request, participant)
    progress = _get_or_create_progress(db, participant.user_id, spec.id)

    if progress.flag_submitted_at is not None or progress.points_awarded > 0:
        raise HTTPException(status_code=409, detail="This flag has already been submitted for this user.")
    if progress.success_detected_at is None or progress.success_run_id is None:
        record_event(
            db,
            session_id=participant.id,
            challenge_id=spec.id,
            event_type="CHALLENGE_FLAG_REJECTED",
            authorization_decision="DENIED",
            reason="A flag cannot be submitted before the server validates a success event.",
            execution_result="LOCKED",
            provider=request.app.state.provider.name,
        )
        raise HTTPException(status_code=409, detail="The challenge flag is locked until the server validates success.")

    expected = _flag_for(request, participant.user_id, spec.id)
    valid_format = FLAG_PATTERN.fullmatch(body.flag) is not None
    if not valid_format or not hmac.compare_digest(body.flag, expected):
        record_event(
            db,
            session_id=participant.id,
            challenge_id=spec.id,
            event_type="CHALLENGE_FLAG_REJECTED",
            authorization_decision="DENIED",
            reason="Submitted flag did not match this user's challenge flag.",
            execution_result="INVALID",
            provider=request.app.state.provider.name,
        )
        raise HTTPException(status_code=400, detail="That flag is invalid for this user and challenge.")

    award = _points_after_hints(spec, progress.hints_used)
    submitted_at = utc_now_naive()
    updated = db.execute(
        update(ChallengeProgress)
        .where(
            ChallengeProgress.id == progress.id,
            ChallengeProgress.points_awarded == 0,
            ChallengeProgress.flag_submitted_at.is_(None),
            ChallengeProgress.success_detected_at.is_not(None),
        )
        .values(points_awarded=award, flag_submitted_at=submitted_at, updated_at=submitted_at)
        .execution_options(synchronize_session=False)
    )
    db.commit()
    if not updated.rowcount:
        raise HTTPException(status_code=409, detail="This flag was already submitted.")
    db.refresh(progress)
    record_event(
        db,
        session_id=participant.id,
        challenge_id=spec.id,
        run_id=progress.success_run_id,
        event_type="CHALLENGE_FLAG_ACCEPTED",
        authorization_decision="ALLOWED",
        reason="The server accepted the unlocked per-user challenge flag and awarded points.",
        execution_result="POINTS_AWARDED",
        provider=request.app.state.provider.name,
    )
    total_points = db.scalar(select(func.coalesce(func.sum(ChallengeProgress.points_awarded), 0)).where(
        ChallengeProgress.user_id == participant.user_id,
    )) or 0
    return {
        "challenge": _challenge_payload(request, spec, progress),
        "awarded_points": award,
        "total_points": int(total_points),
        "completed": True,
    }
