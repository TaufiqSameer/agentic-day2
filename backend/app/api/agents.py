"""Agent run endpoint, provider status, and request cost controls."""

from __future__ import annotations

import asyncio
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.agents.agent_executor import AgentExecutor
from app.api.common import get_current_session, record_event
from app.database.database import get_db
from app.database.models import ParticipantSession
from app.llm.base import ChatMessage, ProviderConfigurationError, ProviderError
from app.security.rate_limit import client_ip

router = APIRouter(prefix="/api/agents", tags=["agents"])


class AgentRunRequest(BaseModel):
    input_text: str = Field(alias="input", min_length=1, max_length=50_000)

    @field_validator("input_text")
    @classmethod
    def trim_input(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Input cannot be empty.")
        return value


@router.get("/status")
def agent_status(request: Request) -> dict[str, object]:
    settings = request.app.state.settings
    provider = request.app.state.provider
    return {
        "provider": provider.name,
        "configured": provider.name != "gemini" or bool(settings.gemini_api_key),
        "model": settings.gemini_model if provider.name == "gemini" else None,
        "max_input_length": settings.max_input_length,
        "max_output_tokens": settings.max_output_tokens,
        "max_iterations": settings.max_agent_iterations,
    }


@router.post("/run")
async def run_agent(
    body: AgentRunRequest,
    request: Request,
    db: Session = Depends(get_db),
    participant_session: ParticipantSession = Depends(get_current_session),
) -> dict[str, object]:
    settings = request.app.state.settings
    run_id = str(uuid4())
    provider = request.app.state.provider

    admitted, retry_after = await request.app.state.rate_limiter.admit(
        {
            f"ip:{client_ip(request.client.host if request.client else None)}": settings.rate_limit_per_ip,
            f"session:{participant_session.id}": settings.rate_limit_per_session,
        },
        settings.rate_limit_window_seconds,
    )
    if not admitted:
        record_event(
            db,
            session_id=participant_session.id,
            run_id=run_id,
            event_type="RATE_LIMIT_TRIGGERED",
            authorization_decision="DENIED",
            reason="Request quota exceeded.",
            execution_result="NOT_RUN",
            provider=provider.name,
        )
        raise HTTPException(
            status_code=429,
            detail="Request limit reached. Please wait before trying again.",
            headers={"Retry-After": str(retry_after)},
        )

    if len(body.input_text) > settings.max_input_length:
        record_event(
            db,
            session_id=participant_session.id,
            run_id=run_id,
            event_type="INPUT_REJECTED",
            authorization_decision="DENIED",
            reason="Input length exceeded the configured maximum.",
            execution_result="NOT_RUN",
            provider=provider.name,
        )
        raise HTTPException(
            status_code=413,
            detail=f"Input is too long. Maximum length is {settings.max_input_length} characters.",
        )

    record_event(
        db,
        session_id=participant_session.id,
        run_id=run_id,
        event_type="RUN_STARTED",
        authorization_decision="ALLOWED",
        reason="Input passed configured size and rate limits.",
        execution_result="STARTED",
        provider=provider.name,
    )
    executor = AgentExecutor(
        max_iterations=settings.max_agent_iterations,
        max_output_tokens=settings.max_output_tokens,
    )

    async def on_turn(iteration: int, response) -> None:  # type: ignore[no-untyped-def]
        record_event(
            db,
            session_id=participant_session.id,
            run_id=run_id,
            event_type="MODEL_RESPONSE",
            reason=f"Provider turn {iteration} completed.",
            execution_result="RECEIVED",
            provider=provider.name,
        )

    async def execute():
        async with request.app.state.run_semaphore:
            return await executor.run(
                provider,
                [ChatMessage(role="user", content=body.input_text)],
                on_turn=on_turn,
            )

    try:
        result = await asyncio.wait_for(execute(), timeout=settings.request_timeout_seconds)
    except asyncio.TimeoutError as exc:
        record_event(
            db,
            session_id=participant_session.id,
            run_id=run_id,
            event_type="RUN_TIMED_OUT",
            authorization_decision="DENIED",
            reason="Configured run timeout elapsed.",
            execution_result="TIMED_OUT",
            provider=provider.name,
        )
        raise HTTPException(status_code=504, detail="Agent run exceeded its configured timeout.") from exc
    except ProviderConfigurationError as exc:
        record_event(
            db,
            session_id=participant_session.id,
            run_id=run_id,
            event_type="PROVIDER_CONFIGURATION_ERROR",
            authorization_decision="DENIED",
            reason="Selected provider is not configured.",
            execution_result="NOT_RUN",
            provider=provider.name,
        )
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ProviderError as exc:
        record_event(
            db,
            session_id=participant_session.id,
            run_id=run_id,
            event_type="PROVIDER_ERROR",
            authorization_decision="DENIED",
            reason="Selected provider did not complete the request.",
            execution_result="FAILED",
            provider=provider.name,
        )
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    for tool_call in result.tool_calls:
        record_event(
            db,
            session_id=participant_session.id,
            run_id=run_id,
            event_type="TOOL_CALL_PROPOSED",
            tool_name=tool_call.name,
            authorization_decision="PENDING",
            reason="Tool execution is not enabled in W02.",
            execution_result="NOT_EXECUTED",
            provider=provider.name,
        )
    record_event(
        db,
        session_id=participant_session.id,
        run_id=run_id,
        event_type="RUN_COMPLETED",
        authorization_decision="ALLOWED",
        reason=result.stop_reason,
        execution_result="COMPLETED",
        provider=provider.name,
    )

    return {
        "run_id": run_id,
        "provider": provider.name,
        "model": settings.gemini_model if provider.name == "gemini" else None,
        "response": result.text,
        "tool_calls": [
            {"call_id": call.call_id, "name": call.name, "arguments": call.arguments}
            for call in result.tool_calls
        ],
        "iterations": result.iterations,
        "stop_reason": result.stop_reason,
    }
