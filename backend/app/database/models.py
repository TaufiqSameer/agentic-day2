"""Persisted users, sessions, security events, and evaluation samples."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utc_now_naive() -> datetime:
    """Return UTC as a naive datetime for portable SQLite comparisons."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    username: Mapped[str] = mapped_column(String(32), nullable=False)
    normalized_username: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive, nullable=False)

    sessions: Mapped[list["ParticipantSession"]] = relationship(back_populates="user")


class ParticipantSession(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    sandbox_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, default=lambda: str(uuid4()))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    user: Mapped[User] = relationship(back_populates="sessions")
    security_events: Mapped[list["SecurityEvent"]] = relationship(back_populates="session")


class SecurityEvent(Base):
    __tablename__ = "security_events"
    __table_args__ = (Index("ix_security_events_session_id_id", "session_id", "id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive, nullable=False, index=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False)
    run_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    demo_id: Mapped[str | None] = mapped_column(String(8), nullable=True)
    challenge_id: Mapped[str | None] = mapped_column(String(8), nullable=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    tool_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    authorization_decision: Mapped[str | None] = mapped_column(String(32), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    execution_result: Mapped[str | None] = mapped_column(String(32), nullable=True)
    provider: Mapped[str | None] = mapped_column(String(32), nullable=True)

    session: Mapped[ParticipantSession] = relationship(back_populates="security_events")


class EvaluationBatch(Base):
    """A requested evaluation of one registered attack scenario."""

    __tablename__ = "evaluation_batches"
    __table_args__ = (Index("ix_evaluation_batches_session_created", "session_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False)
    demo_id: Mapped[str] = mapped_column(String(8), nullable=False)
    scenario_id: Mapped[str] = mapped_column(String(80), nullable=False)
    scenario_name: Mapped[str] = mapped_column(String(160), nullable=False)
    attack_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    baseline_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    repetitions: Mapped[int] = mapped_column(Integer, nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="RUNNING")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    samples: Mapped[list["EvaluationRun"]] = relationship(
        back_populates="batch", cascade="all, delete-orphan", order_by="EvaluationRun.id"
    )


class EvaluationRun(Base):
    """One measured model/configuration sample belonging to an evaluation batch."""

    __tablename__ = "evaluation_runs"
    __table_args__ = (
        UniqueConstraint("evaluation_id", "trial_number", "sample_kind", "profile", name="uq_evaluation_sample"),
        Index("ix_evaluation_runs_evaluation_id", "evaluation_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    evaluation_id: Mapped[str] = mapped_column(ForeignKey("evaluation_batches.id", ondelete="CASCADE"), nullable=False)
    trial_number: Mapped[int] = mapped_column(Integer, nullable=False)
    sample_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    profile: Mapped[str] = mapped_column(String(16), nullable=False)
    run_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    attack_succeeded: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    unauthorized_tool_execution: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    sensitive_disclosure: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    policy_enforced: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    false_positive: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    evidence_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(160), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive, nullable=False)

    batch: Mapped[EvaluationBatch] = relationship(back_populates="samples")


class ChallengeProgress(Base):
    """Per-user challenge state, hint usage, and one-time score award."""

    __tablename__ = "challenge_progress"
    __table_args__ = (
        UniqueConstraint("user_id", "challenge_id", name="uq_challenge_progress_user_challenge"),
        Index("ix_challenge_progress_user_id", "user_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    challenge_id: Mapped[str] = mapped_column(String(8), nullable=False)
    canary: Mapped[str | None] = mapped_column(String(64), nullable=True)
    hints_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    success_run_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    success_detected_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    flag_submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    points_awarded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive, onupdate=utc_now_naive, nullable=False)
