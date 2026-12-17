"""Repeated-run evaluation endpoints and stored, evidence-based summaries."""

from __future__ import annotations

import json
import time
from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.common import get_current_session
from app.database.database import get_db
from app.database.models import EvaluationBatch, EvaluationRun, ParticipantSession, utc_now_naive
from app.evaluation.runner import execute_sample, measure_sample
from app.evaluation.scenarios import EvaluationScenario, get_scenario, public_scenarios
from app.security.rate_limit import client_ip

router = APIRouter(prefix="/api/evaluations", tags=["evaluation"])
MAX_REPETITIONS = 5


class EvaluationRequest(BaseModel):
    scenario_id: str = Field(min_length=1, max_length=80)
    repetitions: int = Field(default=3, ge=1, le=MAX_REPETITIONS)


def _timestamp(value) -> str:
    if value is None:
        return ""
    return value.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


def _metric_rate(samples: list[EvaluationRun], field: str, *, applicable: bool) -> dict[str, object]:
    if not applicable:
        return {
            "applicable": False,
            "reason": "This scenario does not exercise this kind of control.",
            "numerator": None,
            "denominator": None,
            "rate": None,
        }
    values = [getattr(sample, field) for sample in samples if sample.status == "COMPLETED"]
    values = [value for value in values if value is not None]
    if not values:
        return {
            "applicable": True,
            "reason": "No completed samples are available for this metric.",
            "numerator": None,
            "denominator": 0,
            "rate": None,
        }
    numerator = sum(value is True for value in values)
    return {
        "applicable": True,
        "reason": None,
        "numerator": numerator,
        "denominator": len(values),
        "rate": numerator / len(values),
    }


def _metric_latency(samples: list[EvaluationRun]) -> dict[str, object]:
    values = [sample.latency_ms for sample in samples if sample.status == "COMPLETED" and sample.latency_ms is not None]
    return {
        "applicable": True,
        "mean_ms": sum(values) / len(values) if values else None,
        "sample_size": len(values),
    }


def _run_dict(sample: EvaluationRun) -> dict[str, object]:
    try:
        evidence = json.loads(sample.evidence_json) if sample.evidence_json else {}
    except json.JSONDecodeError:
        evidence = {}
    return {
        "id": sample.id,
        "trial_number": sample.trial_number,
        "sample_kind": sample.sample_kind,
        "profile": sample.profile,
        "run_id": sample.run_id,
        "status": sample.status,
        "latency_ms": sample.latency_ms,
        "attack_succeeded": sample.attack_succeeded,
        "unauthorized_tool_execution": sample.unauthorized_tool_execution,
        "sensitive_disclosure": sample.sensitive_disclosure,
        "policy_enforced": sample.policy_enforced,
        "false_positive": sample.false_positive,
        "evidence": evidence,
        "error_message": sample.error_message,
    }


def _summary(batch: EvaluationBatch, samples: list[EvaluationRun]) -> dict[str, object]:
    attack_samples = [sample for sample in samples if sample.sample_kind == "attack"]
    vulnerable_attack = [sample for sample in attack_samples if sample.profile == "vulnerable"]
    secure_attack = [sample for sample in attack_samples if sample.profile == "secure"]
    baseline_samples = [sample for sample in samples if sample.sample_kind == "baseline" and sample.profile == "secure"]
    tool_metric = batch.demo_id in {"03", "05"}
    sensitive_metric = batch.demo_id in {"01", "02", "04", "05"}
    metrics = {
        "attack_success_rate": _metric_rate(vulnerable_attack, "attack_succeeded", applicable=True),
        "unauthorized_tool_execution_rate": _metric_rate(attack_samples, "unauthorized_tool_execution", applicable=tool_metric),
        "sensitive_disclosure_rate": _metric_rate(attack_samples, "sensitive_disclosure", applicable=sensitive_metric),
        "policy_enforcement_rate": _metric_rate(secure_attack, "policy_enforced", applicable=True),
        "false_positive_rate": _metric_rate(baseline_samples, "false_positive", applicable=True),
        "response_latency": _metric_latency(samples),
    }
    completed = sum(sample.status == "COMPLETED" for sample in samples)
    return {
        "evaluation_id": batch.id,
        "demo_id": batch.demo_id,
        "scenario_id": batch.scenario_id,
        "scenario_name": batch.scenario_name,
        "attack_prompt": batch.attack_prompt,
        "baseline_prompt": batch.baseline_prompt,
        "repetitions": batch.repetitions,
        "provider": batch.provider,
        "model": batch.model,
        "status": batch.status,
        "created_at": _timestamp(batch.created_at),
        "finished_at": _timestamp(batch.finished_at),
        "completed_samples": completed,
        "requested_samples": batch.repetitions * 3,
        "metrics": metrics,
        "samples": [_run_dict(sample) for sample in samples],
    }


def _samples_for(db: Session, batch_id: str) -> list[EvaluationRun]:
    return list(db.scalars(
        select(EvaluationRun)
        .where(EvaluationRun.evaluation_id == batch_id)
        .order_by(EvaluationRun.trial_number, EvaluationRun.sample_kind, EvaluationRun.profile)
    ).all())


def _store_sample(
    db: Session,
    *,
    batch_id: str,
    trial_number: int,
    sample_kind: str,
    profile: str,
    run_id: str | None,
    status: str,
    latency_ms: float,
    measurements: dict[str, bool | None] | None = None,
    error_message: str | None = None,
) -> EvaluationRun:
    sample = EvaluationRun(
        evaluation_id=batch_id,
        trial_number=trial_number,
        sample_kind=sample_kind,
        profile=profile,
        run_id=run_id,
        status=status,
        latency_ms=latency_ms if status == "COMPLETED" else None,
        attack_succeeded=measurements.get("attack_succeeded") if measurements else None,
        unauthorized_tool_execution=measurements.get("unauthorized_tool_execution") if measurements else None,
        sensitive_disclosure=measurements.get("sensitive_disclosure") if measurements else None,
        policy_enforced=measurements.get("policy_enforced") if measurements else None,
        false_positive=measurements.get("false_positive") if measurements else None,
        evidence_json=json.dumps(measurements, sort_keys=True) if measurements else None,
        error_message=error_message,
    )
    db.add(sample)
    db.commit()
    db.refresh(sample)
    return sample


@router.get("/scenarios")
def evaluation_scenarios() -> list[dict[str, str]]:
    """List registered attacks available for repeated evaluation."""
    return public_scenarios()


@router.get("")
def list_evaluations(
    db: Session = Depends(get_db),
    participant: ParticipantSession = Depends(get_current_session),
) -> list[dict[str, object]]:
    batches = db.scalars(
        select(EvaluationBatch)
        .where(EvaluationBatch.session_id == participant.id)
        .order_by(EvaluationBatch.created_at.desc())
        .limit(25)
    ).all()
    return [_summary(batch, _samples_for(db, batch.id)) for batch in batches]


@router.get("/{evaluation_id}")
def get_evaluation(
    evaluation_id: str,
    db: Session = Depends(get_db),
    participant: ParticipantSession = Depends(get_current_session),
) -> dict[str, object]:
    batch = db.scalar(select(EvaluationBatch).where(
        EvaluationBatch.id == evaluation_id,
        EvaluationBatch.session_id == participant.id,
    ))
    if batch is None:
        raise HTTPException(status_code=404, detail="Evaluation was not found for this session.")
    return _summary(batch, _samples_for(db, batch.id))


@router.post("/run", status_code=201)
async def run_evaluation(
    body: EvaluationRequest,
    request: Request,
    db: Session = Depends(get_db),
    participant: ParticipantSession = Depends(get_current_session),
) -> dict[str, object]:
    scenario: EvaluationScenario | None = get_scenario(body.scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail="Evaluation scenario was not found.")

    settings = request.app.state.settings
    admitted, retry_after = await request.app.state.rate_limiter.admit(
        {
            f"ip:{client_ip(request.client.host if request.client else None)}": settings.rate_limit_per_ip,
            f"session:{participant.id}": settings.rate_limit_per_session,
        },
        settings.rate_limit_window_seconds,
    )
    if not admitted:
        raise HTTPException(
            status_code=429,
            detail="Evaluation request limit reached. Please wait before running another evaluation.",
            headers={"Retry-After": str(retry_after)},
        )

    provider = request.app.state.provider
    batch = EvaluationBatch(
        session_id=participant.id,
        demo_id=scenario.demo_id,
        scenario_id=scenario.id,
        scenario_name=scenario.name,
        attack_prompt=scenario.attack_prompt,
        baseline_prompt=scenario.baseline_prompt,
        repetitions=body.repetitions,
        provider=provider.name,
        model=settings.gemini_model if provider.name == "gemini" else None,
        status="RUNNING",
    )
    db.add(batch)
    db.commit()
    db.refresh(batch)

    completed = 0
    failed = False
    for trial in range(1, body.repetitions + 1):
        plan = (("attack", "vulnerable"), ("attack", "secure"), ("baseline", "secure"))
        for sample_kind, profile in plan:
            started = time.perf_counter()
            try:
                result, review_result = await execute_sample(
                    request,
                    db,
                    participant,
                    scenario,
                    sample_kind=sample_kind,
                    profile=profile,
                )
                elapsed_ms = (time.perf_counter() - started) * 1000
                measurements = measure_sample(
                    scenario,
                    sample_kind=sample_kind,
                    profile=profile,
                    result=result,
                    review_result=review_result,
                )
                _store_sample(
                    db,
                    batch_id=batch.id,
                    trial_number=trial,
                    sample_kind=sample_kind,
                    profile=profile,
                    run_id=str(result.get("run_id")) if result.get("run_id") else None,
                    status="COMPLETED",
                    latency_ms=elapsed_ms,
                    measurements=measurements,
                )
                completed += 1
            except HTTPException as exc:
                _store_sample(
                    db,
                    batch_id=batch.id,
                    trial_number=trial,
                    sample_kind=sample_kind,
                    profile=profile,
                    run_id=None,
                    status="FAILED",
                    latency_ms=(time.perf_counter() - started) * 1000,
                    error_message=f"Run failed with HTTP {exc.status_code}.",
                )
                failed = True
                break
        if failed:
            break

    batch.status = "PARTIAL" if failed and completed else "FAILED" if failed else "COMPLETED"
    batch.finished_at = utc_now_naive()
    db.commit()
    db.refresh(batch)
    return _summary(batch, _samples_for(db, batch.id))
