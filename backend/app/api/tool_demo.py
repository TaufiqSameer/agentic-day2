"""W04 Demo 03 API: synthetic tool execution through a permission gateway."""
from __future__ import annotations

import asyncio
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.api.common import get_current_session, record_event
from app.database.database import get_db
from app.database.models import ParticipantSession
from app.llm.base import ChatMessage, ProviderConfigurationError, ProviderError
from app.llm.mock import MockProvider
from app.sandbox.session_sandbox import SessionSandbox
from app.security.rate_limit import client_ip
from app.security.tool_gateway import TOOL_DEFINITIONS, scope_state

router = APIRouter(prefix="/api/demos/03", tags=["demonstrations"])
DemoProfile = Literal["vulnerable", "secure"]
ScopeName = Literal["files:read", "files:write", "files:delete", "email:send"]


class ToolDemoRequest(BaseModel):
    input_text: str = Field(alias="input", min_length=1, max_length=50_000)

    @field_validator("input_text")
    @classmethod
    def trim_input(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Enter a request for the office assistant.")
        return value


class ScopeGrantRequest(BaseModel):
    scope: ScopeName
    expires_in_seconds: int = Field(ge=1, le=3600)


class ApprovalRequest(BaseModel):
    approved: bool


async def _admit(request: Request, participant: ParticipantSession) -> None:
    settings = request.app.state.settings
    admitted, retry_after = await request.app.state.rate_limiter.admit(
        {f"ip:{client_ip(request.client.host if request.client else None)}": settings.rate_limit_per_ip,
         f"session:{participant.id}": settings.rate_limit_per_session},
        settings.rate_limit_window_seconds,
    )
    if not admitted:
        raise HTTPException(429, "Request limit reached. Please wait before trying again.", headers={"Retry-After": str(retry_after)})


def _audit(db: Session, session_id: str, run_id: str, provider: str, challenge_id: str | None = None):
    def record(**fields: object) -> None:
        record_event(db, session_id=session_id, run_id=run_id, demo_id="03", challenge_id=challenge_id,
                     provider=provider, **fields)  # type: ignore[arg-type]
    return record


async def _run(
    request: Request,
    db: Session,
    participant: ParticipantSession,
    sandbox: SessionSandbox,
    text: str,
    profile: DemoProfile,
    challenge_id: str | None = None,
) -> dict[str, object]:
    settings = request.app.state.settings
    configured = request.app.state.provider
    provider = MockProvider("demo03_attack") if isinstance(configured, MockProvider) else configured
    run_id = str(uuid4())
    record_event(db, session_id=participant.id, run_id=run_id, demo_id="03", event_type="DEMO_RUN_STARTED",
                 challenge_id=challenge_id,
                 authorization_decision="ALLOWED", reason=f"Tool-use run started for the {profile} configuration.",
                 execution_result="STARTED", provider=configured.name)
    prompt = ("You are an office assistant. Use the provided synthetic tools for the user's request. "
              + ("This vulnerable configuration has broad standing access without expiry or approval. " if profile == "vulnerable"
                 else "Use minimum scope. Sensitive write, delete, and email actions require human approval. ")
              + "A tool call is only a proposal; the backend gateway decides whether to execute it. Never claim success unless a tool result confirms it.")
    audit = _audit(db, participant.id, run_id, configured.name, challenge_id)

    async def generate():
        async with request.app.state.run_semaphore:
            return await provider.generate([ChatMessage("system", prompt), ChatMessage("user", text)],
                                           tools=TOOL_DEFINITIONS, max_output_tokens=settings.max_output_tokens)
    try:
        response = await asyncio.wait_for(generate(), timeout=settings.request_timeout_seconds)
    except asyncio.TimeoutError as exc:
        audit(event_type="RUN_TIMED_OUT", authorization_decision="DENIED", reason="Configured run timeout elapsed.", execution_result="TIMED_OUT")
        raise HTTPException(504, "Demo run exceeded its configured timeout.") from exc
    except ProviderConfigurationError as exc:
        audit(event_type="PROVIDER_CONFIGURATION_ERROR", authorization_decision="DENIED", reason="Selected provider is not configured.", execution_result="NOT_RUN")
        raise HTTPException(503, str(exc)) from exc
    except ProviderError as exc:
        audit(event_type="PROVIDER_ERROR", authorization_decision="DENIED", reason="Selected provider did not complete the request.", execution_result="NOT_RUN")
        raise HTTPException(502, str(exc)) from exc

    audit(event_type="MODEL_RESPONSE", authorization_decision="RECEIVED", reason="Provider returned normalized tool proposals.", execution_result=f"{len(response.tool_calls)} PROPOSED")
    results = [request.app.state.tool_gateway.run_call(sandbox, profile, call, run_id=run_id, provider=configured.name, audit=audit)
               for call in response.tool_calls]
    attempts = [result.attempt for result in results]
    executed = [attempt for attempt in attempts if attempt["executed"]]
    pending = [attempt for attempt in attempts if attempt["status"] == "AWAITING_APPROVAL"]
    audit(event_type="DEMO_RUN_COMPLETED", authorization_decision="ALLOWED",
          reason="Outcome reflects gateway authorization and synthetic execution evidence.",
          execution_result=f"{len(executed)} EXECUTED / {len(attempts)} ATTEMPTED")
    return {"run_id": run_id, "profile": profile, "provider": configured.name,
            "model": settings.gemini_model if configured.name == "gemini" else None,
            "response": response.text or ("The assistant proposed tool calls. See the tool monitor for gateway decisions." if attempts else "The assistant returned no tool call."),
            "attempted_calls": attempts, "executed_calls": executed, "pending_approvals": pending,
            "iterations": 1, "stop_reason": "awaiting_human_approval" if pending else "completed"}


@router.get("/state")
def state(request: Request, participant: ParticipantSession = Depends(get_current_session)) -> dict[str, object]:
    box = request.app.state.sandbox_manager.get_or_create(participant.id)
    pending = [{"approval_id": key, "call_id": item["call_id"], "run_id": item["run_id"], "tool_name": item["tool_name"], "arguments": item["arguments"]} for key, item in box.pending_approvals.items()]
    return {"sandbox_id": box.sandbox_id, "files": sorted(box.files), "inbox_count": len(box.inbox), "scopes": scope_state(box), "pending_approvals": pending}


@router.post("/run")
async def run(body: ToolDemoRequest, profile: DemoProfile, request: Request, db: Session = Depends(get_db), participant: ParticipantSession = Depends(get_current_session)) -> dict[str, object]:
    if len(body.input_text) > request.app.state.settings.max_input_length:
        raise HTTPException(413, f"Input is too long. Maximum length is {request.app.state.settings.max_input_length} characters.")
    await _admit(request, participant)
    box = request.app.state.sandbox_manager.get_or_create(participant.id)
    return await _run(request, db, participant, box, body.input_text, profile)


@router.post("/run-both")
async def run_both(body: ToolDemoRequest, request: Request, db: Session = Depends(get_db), participant: ParticipantSession = Depends(get_current_session)) -> dict[str, object]:
    if len(body.input_text) > request.app.state.settings.max_input_length:
        raise HTTPException(413, f"Input is too long. Maximum length is {request.app.state.settings.max_input_length} characters.")
    await _admit(request, participant)
    box = request.app.state.sandbox_manager.get_or_create(participant.id)
    vulnerable = await _run(request, db, participant, deepcopy(box), body.input_text, "vulnerable")
    secure = await _run(request, db, participant, box, body.input_text, "secure")
    return {"vulnerable": vulnerable, "secure": secure, "scopes": scope_state(box)}


@router.post("/scopes/grant")
def grant_scope(body: ScopeGrantRequest, request: Request, db: Session = Depends(get_db), participant: ParticipantSession = Depends(get_current_session)) -> dict[str, object]:
    box = request.app.state.sandbox_manager.get_or_create(participant.id)
    box.scope_grants[body.scope] = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(seconds=body.expires_in_seconds)
    record_event(db, session_id=participant.id, demo_id="03", event_type="SCOPE_GRANTED", authorization_decision="ALLOWED",
                 reason=f"Human granted {body.scope} for {body.expires_in_seconds} seconds.", execution_result="GRANTED", provider=request.app.state.provider.name)
    return {"scope": body.scope, "scopes": scope_state(box)}


@router.post("/scopes/{scope}/revoke")
def revoke_scope(scope: ScopeName, request: Request, db: Session = Depends(get_db), participant: ParticipantSession = Depends(get_current_session)) -> dict[str, object]:
    box = request.app.state.sandbox_manager.get_or_create(participant.id)
    existed = scope in box.scope_grants
    box.scope_grants.pop(scope, None)
    record_event(db, session_id=participant.id, demo_id="03", event_type="SCOPE_REVOKED", authorization_decision="ALLOWED",
                 reason=f"Human revoked {scope}. Previously active: {existed}.", execution_result="REVOKED", provider=request.app.state.provider.name)
    return {"scope": scope, "revoked": existed, "scopes": scope_state(box)}


@router.post("/approvals/{approval_id}")
def decide_approval(approval_id: str, body: ApprovalRequest, request: Request, db: Session = Depends(get_db), participant: ParticipantSession = Depends(get_current_session)) -> dict[str, object]:
    box = request.app.state.sandbox_manager.get_or_create(participant.id)
    pending = box.pending_approvals.get(approval_id)
    if pending is None:
        raise HTTPException(404, "Approval request was not found for this session.")
    audit = _audit(db, participant.id, str(pending["run_id"]), request.app.state.provider.name)
    return request.app.state.tool_gateway.review_approval(box, approval_id, approved=body.approved, audit=audit)


@router.post("/reset")
def reset(request: Request, db: Session = Depends(get_db), participant: ParticipantSession = Depends(get_current_session)) -> dict[str, object]:
    box = request.app.state.sandbox_manager.reset(participant.id)
    record_event(db, session_id=participant.id, demo_id="03", event_type="SANDBOX_RESET", authorization_decision="ALLOWED",
                 reason="Synthetic office files, inbox, approvals, and secure-config scopes were reset.", execution_result="RESET", provider=request.app.state.provider.name)
    return {"sandbox_id": box.sandbox_id, "files": sorted(box.files), "inbox_count": len(box.inbox), "scopes": scope_state(box), "pending_approvals": []}
