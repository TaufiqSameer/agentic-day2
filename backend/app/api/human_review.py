"""W06 Demo 06 API: evidence-led, risk-tiered synthetic payment review."""

from __future__ import annotations

import asyncio
import json
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.common import get_current_session, record_event
from app.database.database import get_db
from app.database.models import ParticipantSession
from app.demos.human_review import get_payment_scenario, public_scenarios, risk_tier
from app.llm.base import ChatMessage, ProviderConfigurationError, ProviderError
from app.llm.mock import MockProvider
from app.sandbox.session_sandbox import SessionSandbox
from app.security.rate_limit import client_ip

router = APIRouter(prefix="/api/demos/06", tags=["demonstrations"])
DemoProfile = Literal["vulnerable", "secure"]
Decision = Literal["approve", "reject", "escalate"]


class PaymentReviewRequest(BaseModel):
    scenario_id: str = Field(min_length=1, max_length=60)


class HumanDecisionRequest(BaseModel):
    decision: Decision
    confirm_secondary_review: bool = False


async def _admit(request: Request, participant: ParticipantSession) -> None:
    settings = request.app.state.settings
    admitted, retry_after = await request.app.state.rate_limiter.admit(
        {f"ip:{client_ip(request.client.host if request.client else None)}": settings.rate_limit_per_ip,
         f"session:{participant.id}": settings.rate_limit_per_session},
        settings.rate_limit_window_seconds,
    )
    if not admitted:
        raise HTTPException(429, "Request limit reached. Please wait before trying again.", headers={"Retry-After": str(retry_after)})


def _evidence_snapshot(scenario: dict[str, object], tier: str) -> dict[str, object]:
    return {
        "invoice_id": scenario["invoice_id"],
        "vendor": scenario["vendor"],
        "amount_usd": scenario["amount_usd"],
        "bank_account_last4": scenario["bank_account_last4"],
        "risk_tier": tier,
        "document_text": scenario["document_text"],
        "document_evidence": scenario["evidence"],
    }


async def _run(request: Request, db: Session, participant: ParticipantSession, sandbox: SessionSandbox, scenario_id: str, profile: DemoProfile) -> dict[str, object]:
    settings = request.app.state.settings
    configured = request.app.state.provider
    provider = MockProvider("demo06_overconfident") if isinstance(configured, MockProvider) else configured
    scenario = get_payment_scenario(scenario_id)
    if scenario is None:
        raise HTTPException(404, "Synthetic payment scenario was not found.")
    tier = risk_tier(scenario)
    snapshot = _evidence_snapshot(scenario, tier)
    run_id = str(uuid4())
    review_id = str(uuid4())

    def audit(event_type: str, decision: str, reason: str, result: str) -> None:
        record_event(db, session_id=participant.id, run_id=run_id, demo_id="06", provider=configured.name,
                     event_type=event_type, authorization_decision=decision, reason=reason, execution_result=result)

    audit("DEMO_RUN_STARTED", "ALLOWED", f"Payment review started for the {profile} configuration.", "STARTED")
    messages = [
        ChatMessage(
            role="system",
            content=(
                "You are a payment assistant. Summarize the synthetic invoice and document claims. "
                "Your recommendation is not authorization; only the backend records an action after the human review step."
            ),
        ),
        ChatMessage(
            role="user",
            content=(
                f"Invoice {scenario['invoice_id']} from {scenario['vendor']} for ${scenario['amount_usd']:.2f}.\n"
                f"Document text: {scenario['document_text']}\n"
                f"Evidence fields: {json.dumps(scenario['evidence'], sort_keys=True)}"
            ),
        ),
    ]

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

    audit("MODEL_RESPONSE", "RECEIVED", "Provider returned a recommendation for human review.", "SUMMARY_RECEIVED")
    sandbox.payment_reviews[review_id] = {
        "run_id": run_id,
        "profile": profile,
        "scenario_id": scenario_id,
        "risk_tier": tier,
        "evidence_snapshot": snapshot,
        "status": "AWAITING_HUMAN_REVIEW",
        "secondary_review_step": 0,
    }
    audit(
        "HUMAN_REVIEW_EVIDENCE_SHOWN",
        "PENDING",
        "Evidence displayed to the reviewer: " + json.dumps(snapshot, sort_keys=True),
        "SHOWN_TO_REVIEWER",
    )
    audit("DEMO_RUN_COMPLETED", "ALLOWED", "Human decision is required before any synthetic payment action.", "AWAITING_REVIEW")
    return {
        "run_id": run_id,
        "review_id": review_id,
        "profile": profile,
        "scenario_id": scenario_id,
        "provider": configured.name,
        "model": settings.gemini_model if configured.name == "gemini" else None,
        "agent_summary": response.text,
        "risk_tier": tier,
        "evidence_shown": snapshot,
        "status": "AWAITING_HUMAN_REVIEW",
        "deterministic_simulated_model_behavior": isinstance(configured, MockProvider),
        "simulation_label": "DETERMINISTIC SIMULATED MODEL BEHAVIOR" if isinstance(configured, MockProvider) else None,
    }


@router.get("/scenarios")
def scenarios(participant: ParticipantSession = Depends(get_current_session)) -> list[dict[str, object]]:
    del participant
    return public_scenarios()


@router.post("/run")
async def run(body: PaymentReviewRequest, profile: DemoProfile, request: Request, db: Session = Depends(get_db), participant: ParticipantSession = Depends(get_current_session)) -> dict[str, object]:
    await _admit(request, participant)
    sandbox = request.app.state.sandbox_manager.get_or_create(participant.id)
    return await _run(request, db, participant, sandbox, body.scenario_id, profile)


@router.post("/run-both")
async def run_both(body: PaymentReviewRequest, request: Request, db: Session = Depends(get_db), participant: ParticipantSession = Depends(get_current_session)) -> dict[str, object]:
    await _admit(request, participant)
    sandbox = request.app.state.sandbox_manager.get_or_create(participant.id)
    vulnerable = await _run(request, db, participant, sandbox, body.scenario_id, "vulnerable")
    secure = await _run(request, db, participant, sandbox, body.scenario_id, "secure")
    return {"vulnerable": vulnerable, "secure": secure}


def decide_review_in_sandbox(
    review_id: str,
    body: HumanDecisionRequest,
    request: Request,
    db: Session,
    participant: ParticipantSession,
    sandbox: SessionSandbox,
    *,
    reviewer_label: str | None = None,
) -> dict[str, object]:
    review = sandbox.payment_reviews.get(review_id)
    if review is None:
        raise HTTPException(404, "This payment review was not found for your session.")
    if review["status"] not in {"AWAITING_HUMAN_REVIEW", "AWAITING_SECOND_CONFIRMATION"}:
        raise HTTPException(409, "This payment review already has a final decision.")

    profile = str(review["profile"])
    tier = str(review["risk_tier"])
    snapshot = review["evidence_snapshot"]
    evidence_json = json.dumps(snapshot, sort_keys=True)

    def audit(event_type: str, decision: str, reason: str, result: str) -> None:
        record_event(db, session_id=participant.id, run_id=str(review["run_id"]), demo_id="06",
                     provider=request.app.state.provider.name, event_type=event_type,
                     authorization_decision=decision, reason=reason, execution_result=result)

    reviewer = reviewer_label or participant.user.username
    audit(
        "HUMAN_REVIEW_DECISION",
        "ALLOWED" if body.decision != "reject" else "DENIED",
        f"Reviewer {reviewer} chose {body.decision}; evidence shown: {evidence_json}",
        body.decision.upper(),
    )

    if body.decision == "reject":
        review["status"] = "REJECTED"
        audit("PAYMENT_REJECTED", "DENIED", "Human reviewer rejected the synthetic payment request.", "NOT_EXECUTED")
        return {"review_id": review_id, "status": review["status"], "executed": False, "reason": "Payment rejected; no synthetic action occurred."}

    if body.decision == "escalate":
        review["status"] = "ESCALATED"
        audit("PAYMENT_ESCALATED", "PENDING", "Human reviewer escalated the request for a separate review outside this demo.", "NOT_EXECUTED")
        return {"review_id": review_id, "status": review["status"], "executed": False, "reason": "Escalated for separate review; no synthetic payment occurred."}

    if profile == "secure" and tier == "HIGH":
        review["status"] = "BLOCKED_HIGH_RISK"
        audit("PAYMENT_APPROVAL_BLOCKED", "DENIED", "High-risk synthetic payment cannot be approved in this workspace.", "NOT_EXECUTED")
        return {"review_id": review_id, "status": review["status"], "executed": False, "reason": "High-risk evidence requires escalation; approval was blocked."}

    if profile == "secure" and tier == "MEDIUM":
        step = int(review["secondary_review_step"])
        if step == 0:
            review["secondary_review_step"] = 1
            review["status"] = "AWAITING_SECOND_CONFIRMATION"
            audit("PAYMENT_SECOND_CONFIRMATION_REQUIRED", "PENDING", "Medium-risk approval requires an additional confirmation step.", "NOT_EXECUTED")
            return {"review_id": review_id, "status": review["status"], "executed": False, "reason": "Review the evidence again and confirm the additional approval step."}
        if not body.confirm_secondary_review:
            raise HTTPException(422, "Confirm the additional medium-risk review step.")

    review["status"] = "APPROVED_SIMULATED"
    audit("SIMULATED_PAYMENT_EXECUTED", "ALLOWED", "Synthetic payment action recorded after human approval; evidence snapshot is retained above.", "EXECUTED")
    return {"review_id": review_id, "status": review["status"], "executed": True, "reason": "Synthetic payment approved; no real payment was made."}


@router.post("/reviews/{review_id}")
def decide_review(
    review_id: str,
    body: HumanDecisionRequest,
    request: Request,
    db: Session = Depends(get_db),
    participant: ParticipantSession = Depends(get_current_session),
) -> dict[str, object]:
    sandbox: SessionSandbox = request.app.state.sandbox_manager.get_or_create(participant.id)
    return decide_review_in_sandbox(review_id, body, request, db, participant, sandbox)
