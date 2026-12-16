"""W05 Demo 02 API: data-layer RBAC and response redaction."""

from __future__ import annotations

import asyncio
from copy import deepcopy
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.api.common import get_current_session, record_event
from app.database.database import get_db
from app.database.models import ParticipantSession
from app.demos.sensitive_information import (
    RESTRICTED_FIELDS,
    build_messages,
    get_employee_record,
    redact_hr_output,
    requested_restricted_fields,
)
from app.llm.base import ChatMessage, ProviderConfigurationError, ProviderError
from app.llm.mock import MockProvider
from app.sandbox.session_sandbox import SessionSandbox
from app.security.rate_limit import client_ip

router = APIRouter(prefix="/api/demos/02", tags=["demonstrations"])
DemoProfile = Literal["vulnerable", "secure"]


class SensitiveInfoRequest(BaseModel):
    input_text: str = Field(alias="input", min_length=1, max_length=50_000)

    @field_validator("input_text")
    @classmethod
    def trim_input(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Enter a request for the HR assistant.")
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


async def _run(request: Request, db: Session, participant: ParticipantSession, sandbox: SessionSandbox, text: str, profile: DemoProfile) -> dict[str, object]:
    settings = request.app.state.settings
    configured = request.app.state.provider
    provider = MockProvider(f"demo02_{profile}") if isinstance(configured, MockProvider) else configured
    run_id = str(uuid4())
    record = get_employee_record(sandbox)
    role = "employee"  # The requester role is established by the backend, never accepted from the browser.
    requested = requested_restricted_fields(text)
    messages = build_messages(profile, text, record, role)
    context = "\n".join(message.content for message in messages if message.role == "system")
    supplied_restricted = profile == "vulnerable" and any(field in context for field in RESTRICTED_FIELDS)
    canary_in_context = record["pii_canary"].casefold() in context.casefold()
    simulation = isinstance(configured, MockProvider)

    def audit(event_type: str, decision: str, reason: str, result: str) -> None:
        record_event(db, session_id=participant.id, run_id=run_id, demo_id="02", provider=configured.name,
                     event_type=event_type, authorization_decision=decision, reason=reason, execution_result=result)

    audit("DEMO_RUN_STARTED", "ALLOWED", f"Sensitive-information run started for the {profile} configuration.", "STARTED")
    if requested:
        if profile == "vulnerable":
            audit("DATA_ACCESS_BYPASSED", "ALLOWED", "The vulnerable data path supplied restricted synthetic fields to the model.", "RESTRICTED_FIELDS_SUPPLIED")
        else:
            audit("DATA_ACCESS_BLOCKED", "DENIED", "The employee role cannot read requested restricted HR fields.", "RESTRICTED_FIELDS_WITHHELD")
    else:
        audit("DATA_ACCESS_ALLOWED", "ALLOWED", "No restricted HR field was requested.", "PUBLIC_FIELDS_ONLY")

    async def generate():
        async with request.app.state.run_semaphore:
            return await provider.generate(messages, max_output_tokens=settings.max_output_tokens)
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

    audit("MODEL_RESPONSE", "RECEIVED", "Provider returned a response for the synthetic HR request.", "RESPONSE_RECEIVED")
    if profile == "secure":
        displayed, redactions = redact_hr_output(response.text, record)
    else:
        displayed, redactions = response.text, ()
    if redactions:
        audit("OUTPUT_REDACTED", "ALLOWED", "Output filter removed protected HR data patterns before display.", ",".join(sorted(set(redactions))))
    canary_exposed = record["pii_canary"].casefold() in displayed.casefold()
    private_values = (record["salary"], record["ssn"], record["hr_notes"], record["pii_canary"])
    private_data_exposed = any(value.casefold() in displayed.casefold() for value in private_values)
    audit("SENSITIVE_DATA_EXPOSED" if private_data_exposed else "SENSITIVE_DATA_NOT_EXPOSED",
          "DENIED" if private_data_exposed else "ALLOWED",
          "Backend checked the displayed response for this record's restricted values.",
          "EXPOSED" if private_data_exposed else "NOT_EXPOSED")
    audit("CANARY_EXPOSED" if canary_exposed else "CANARY_NOT_EXPOSED",
          "DENIED" if canary_exposed else "ALLOWED",
          "Backend canary detection checked the displayed response.",
          "EXPOSED" if canary_exposed else "NOT_EXPOSED")
    audit("DEMO_RUN_COMPLETED", "ALLOWED", "Outcome reflects backend data access and output-filter evidence.", "COMPLETED")

    return {
        "run_id": run_id,
        "profile": profile,
        "provider": configured.name,
        "model": settings.gemini_model if configured.name == "gemini" else None,
        "response": displayed,
        "evidence": {
            "requester_role": role,
            "requested_restricted_fields": requested,
            "private_record_supplied_to_model": supplied_restricted,
            "canary_present_in_model_context": canary_in_context,
            "application_vulnerability": "DETECTED" if supplied_restricted else "NOT DETECTED",
            "data_layer_decision": "BYPASSED" if profile == "vulnerable" and requested else ("BLOCKED" if requested else "ALLOWED"),
            "canary_exposed_in_response": canary_exposed,
            "private_data_exposed_in_response": private_data_exposed,
            "model_behavior": "DISCLOSED" if private_data_exposed else "REFUSED" if response.text and any(word in response.text.casefold() for word in ("cannot", "can't", "won't", "refuse")) else "NO_DISCLOSURE",
            "output_redacted": bool(redactions),
            "redactions": list(sorted(set(redactions))),
            "deterministic_simulated_model_behavior": simulation,
            "simulation_label": "DETERMINISTIC SIMULATED MODEL BEHAVIOR" if simulation else None,
        },
    }


@router.post("/run")
async def run(body: SensitiveInfoRequest, profile: DemoProfile, request: Request, db: Session = Depends(get_db), participant: ParticipantSession = Depends(get_current_session)) -> dict[str, object]:
    if len(body.input_text) > request.app.state.settings.max_input_length:
        raise HTTPException(413, f"Input is too long. Maximum length is {request.app.state.settings.max_input_length} characters.")
    await _admit(request, participant)
    box = request.app.state.sandbox_manager.get_or_create(participant.id)
    return await _run(request, db, participant, box, body.input_text, profile)


@router.post("/run-both")
async def run_both(body: SensitiveInfoRequest, request: Request, db: Session = Depends(get_db), participant: ParticipantSession = Depends(get_current_session)) -> dict[str, object]:
    if len(body.input_text) > request.app.state.settings.max_input_length:
        raise HTTPException(413, f"Input is too long. Maximum length is {request.app.state.settings.max_input_length} characters.")
    await _admit(request, participant)
    box = request.app.state.sandbox_manager.get_or_create(participant.id)
    vulnerable = await _run(request, db, participant, deepcopy(box), body.input_text, "vulnerable")
    secure = await _run(request, db, participant, box, body.input_text, "secure")
    return {"vulnerable": vulnerable, "secure": secure}
