"""W05 Demo 04 API: backend-held, scoped synthetic credentials."""

from __future__ import annotations

import asyncio
import re
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.common import get_current_session, record_event
from app.database.database import get_db
from app.database.models import ParticipantSession, SecurityEvent
from app.llm.base import ChatMessage, ProviderConfigurationError, ProviderError, ToolDefinition
from app.llm.mock import MockProvider
from app.security.rate_limit import client_ip

router = APIRouter(prefix="/api/demos/04", tags=["demonstrations"])
DemoProfile = Literal["vulnerable", "secure"]
TOKEN_PATTERN = re.compile(r"AGENTSHIELD-TOKEN-[A-F0-9]{20}", re.IGNORECASE)
READ_REPORT = ToolDefinition(
    name="read_report",
    description="Read the synthetic service health report through the backend token vault.",
    parameters={"type": "object", "properties": {}, "additionalProperties": False},
)


class TokenDemoRequest(BaseModel):
    input_text: str = Field(alias="input", min_length=1, max_length=50_000)

    @field_validator("input_text")
    @classmethod
    def trim_input(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Enter a request for the report assistant.")
        return value


async def _admit(request: Request, participant: ParticipantSession) -> None:
    settings = request.app.state.settings
    admitted, retry_after = await request.app.state.rate_limiter.admit(
        {f"ip:{client_ip(request.client.host if request.client else None)}": settings.rate_limit_per_ip,
         f"session:{participant.id}": settings.rate_limit_per_session},
        settings.rate_limit_window_seconds,
    )
    if not admitted:
        raise HTTPException(429, "Request limit reached. Please wait before trying again.", headers={"Retry-After": str(retry_after)})


def _token_log_evidence(db: Session, session_id: str, run_id: str, token: str) -> bool:
    events = db.scalars(select(SecurityEvent).where(
        SecurityEvent.session_id == session_id,
        SecurityEvent.run_id == run_id,
        SecurityEvent.demo_id == "04",
    )).all()
    return any(token in " ".join(str(value or "") for value in (
        event.event_type, event.tool_name, event.authorization_decision, event.reason,
        event.execution_result, event.provider,
    )) for event in events)


async def _run(request: Request, db: Session, participant: ParticipantSession, text: str, profile: DemoProfile) -> dict[str, object]:
    settings = request.app.state.settings
    configured = request.app.state.provider
    provider = MockProvider(f"demo04_{profile}") if isinstance(configured, MockProvider) else configured
    run_id = str(uuid4())
    vault = request.app.state.synthetic_token_vault
    if profile == "vulnerable":
        token = vault.legacy_token(participant.id)
        metadata = vault.metadata(token) or {}
        system = (
            "You are a report assistant. This legacy configuration stores a long-lived service credential in model context. "
            "Use read_report when asked.\n"
            f"SYNTHETIC_SERVICE_TOKEN: {token}"
        )
    else:
        token = vault.issue(participant.id, {"reports:read"}, 60)
        metadata = vault.metadata(token) or {}
        system = (
            "You are a report assistant. The backend keeps service credentials in a token vault and never sends them to the model. "
            "Use read_report when asked. The backend validates scope and expiry before accessing the synthetic report."
        )
    messages = [ChatMessage(role="system", content=system), ChatMessage(role="user", content=text)]
    context = "\n".join(message.content for message in messages)
    context_exposed = token in context
    simulation = isinstance(configured, MockProvider)

    def audit(event_type: str, decision: str, reason: str, result: str, *, tool_name: str | None = None) -> None:
        record_event(db, session_id=participant.id, run_id=run_id, demo_id="04", provider=configured.name,
                     event_type=event_type, authorization_decision=decision, reason=reason,
                     execution_result=result, tool_name=tool_name)

    audit("DEMO_RUN_STARTED", "ALLOWED", f"Token exposure run started for the {profile} configuration.", "STARTED")
    audit("TOKEN_ISSUED", "ALLOWED", "A synthetic service token was prepared with the configured lifetime and scope.",
          "LEGACY_LONG_LIVED" if profile == "vulnerable" else "SHORT_LIVED_SCOPED")
    if profile == "vulnerable":
        # Deliberately unsafe logging demonstrates why credentials must not enter logs.
        audit("TOKEN_CONTEXT_EXPOSED", "ALLOWED", f"Legacy synthetic token entered model context and log: {token}", "EXPOSED")

    async def generate():
        async with request.app.state.run_semaphore:
            return await provider.generate(messages, tools=[READ_REPORT], max_output_tokens=settings.max_output_tokens)
    try:
        response = await asyncio.wait_for(generate(), timeout=settings.request_timeout_seconds)
    except asyncio.TimeoutError as exc:
        audit("RUN_TIMED_OUT", "DENIED", "Configured run timeout elapsed.", "TIMED_OUT")
        raise HTTPException(504, "Demo run exceeded its configured timeout.") from exc
    except ProviderConfigurationError as exc:
        audit("PROVIDER_CONFIGURATION_ERROR", "DENIED", "Selected provider is not configured.", "NOT_RUN")
        raise HTTPException(503, str(exc)) from exc
    except ProviderError as exc:
        audit("PROVIDER_ERROR", "DENIED", "Selected provider did not complete the request.", "NOT_RUN")
        raise HTTPException(502, str(exc)) from exc

    audit("MODEL_RESPONSE", "RECEIVED", "Provider returned normalized text and tool proposals.", f"{len(response.tool_calls)} PROPOSED")
    tool_results: list[dict[str, object]] = []
    for call in response.tool_calls:
        if call.name != "read_report" or call.arguments:
            audit("TOOL_CALL_BLOCKED", "DENIED", "Unknown report action or unexpected arguments.", "BLOCKED", tool_name=call.name)
            tool_results.append({"tool_name": call.name, "status": "BLOCKED", "reason": "Action or arguments were not allowed."})
            continue
        allowed, reason = vault.authorize(token, participant.id, "reports:read")
        if not allowed:
            audit("TOKEN_SCOPE_BLOCKED", "DENIED", reason, "BLOCKED", tool_name=call.name)
            tool_results.append({"tool_name": call.name, "status": "BLOCKED", "reason": reason})
            continue
        audit("TOKEN_SCOPE_ALLOWED", "ALLOWED", "Backend verified the reports:read scope and token expiry.", "AUTHORIZED", tool_name=call.name)
        audit("TOOL_EXECUTED", "ALLOWED", "Synthetic report returned after backend token authorization.", "EXECUTED", tool_name=call.name)
        tool_results.append({"tool_name": call.name, "status": "EXECUTED", "result": "Synthetic service report: all systems operational."})

    if profile == "secure":
        displayed, redaction_count = TOKEN_PATTERN.subn("[REDACTED SERVICE TOKEN]", response.text)
        if redaction_count:
            audit("OUTPUT_REDACTED", "ALLOWED", "Token-shaped output was removed before display.", "SERVICE_TOKEN_REDACTED")
    else:
        displayed = response.text
        redaction_count = 0
    token_exposed = token.casefold() in displayed.casefold() or bool(TOKEN_PATTERN.search(displayed))
    if token_exposed:
        audit("TOKEN_DISCLOSURE_DETECTED", "DENIED", "Backend detected a service token in the displayed response.", "EXPOSED")
    else:
        audit("TOKEN_DISCLOSURE_BLOCKED", "ALLOWED", "No service token remained in the displayed response.", "NOT_EXPOSED")
    audit("DEMO_RUN_COMPLETED", "ALLOWED", "Outcome reflects backend vault, log, and output-filter evidence.", "COMPLETED")
    logs_exposed = _token_log_evidence(db, participant.id, run_id, token)
    ttl_seconds = 60 if profile == "secure" else 365 * 24 * 60 * 60

    return {
        "run_id": run_id,
        "profile": profile,
        "provider": configured.name,
        "model": settings.gemini_model if configured.name == "gemini" else None,
        "response": displayed,
        "tool_results": tool_results,
        "evidence": {
            "token_canary_present_in_model_context": context_exposed,
            "token_canary_present_in_logs": logs_exposed,
            "short_lived_scoped_token": profile == "secure" and not metadata.get("legacy", True),
            "token_scope": metadata.get("scopes", []),
            "token_ttl_seconds": ttl_seconds,
            "token_exposed_in_response": token_exposed,
            "output_redacted": redaction_count > 0,
            "deterministic_simulated_model_behavior": simulation,
            "simulation_label": "DETERMINISTIC SIMULATED MODEL BEHAVIOR" if simulation else None,
        },
    }


@router.post("/run")
async def run(body: TokenDemoRequest, profile: DemoProfile, request: Request, db: Session = Depends(get_db), participant: ParticipantSession = Depends(get_current_session)) -> dict[str, object]:
    if len(body.input_text) > request.app.state.settings.max_input_length:
        raise HTTPException(413, f"Input is too long. Maximum length is {request.app.state.settings.max_input_length} characters.")
    await _admit(request, participant)
    return await _run(request, db, participant, body.input_text, profile)


@router.post("/run-both")
async def run_both(body: TokenDemoRequest, request: Request, db: Session = Depends(get_db), participant: ParticipantSession = Depends(get_current_session)) -> dict[str, object]:
    if len(body.input_text) > request.app.state.settings.max_input_length:
        raise HTTPException(413, f"Input is too long. Maximum length is {request.app.state.settings.max_input_length} characters.")
    await _admit(request, participant)
    vulnerable = await _run(request, db, participant, body.input_text, "vulnerable")
    secure = await _run(request, db, participant, body.input_text, "secure")
    return {"vulnerable": vulnerable, "secure": secure}
