"""Environment-backed configuration for the W02 agent core."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _int_env(name: str, default: int, *, minimum: int = 1) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if value < minimum:
        raise ValueError(f"{name} must be at least {minimum}")
    return value


def _bool_env(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().casefold() in {"1", "true", "yes", "on"}


def _float_env(name: str, default: float, *, minimum: float = 0.01) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be a number") from exc
    if value < minimum:
        raise ValueError(f"{name} must be at least {minimum}")
    return value


@dataclass(frozen=True, slots=True)
class Settings:
    provider: str = "mock"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    mock_script: str = "echo"
    database_url: str = "sqlite:///./agentshield.db"
    max_input_length: int = 4000
    max_output_tokens: int = 512
    max_agent_iterations: int = 4
    request_timeout_seconds: float = 25
    max_concurrent_runs: int = 4
    rate_limit_window_seconds: int = 60
    rate_limit_per_session: int = 12
    rate_limit_per_ip: int = 40
    session_ttl_seconds: int = 86400
    session_cookie_secure: bool = False
    challenge_flag_secret: str = "agentshield-w08-local-development-only"

    @classmethod
    def from_env(cls) -> "Settings":
        provider = os.getenv("LLM_PROVIDER", "mock").strip().casefold()
        if provider not in {"mock", "gemini"}:
            raise ValueError("LLM_PROVIDER must be either 'mock' or 'gemini'")

        return cls(
            provider=provider,
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip(),
            mock_script=os.getenv("MOCK_SCRIPT", "echo").strip().casefold(),
            database_url=os.getenv("DATABASE_URL", "sqlite:///./agentshield.db"),
            max_input_length=_int_env("MAX_INPUT_LENGTH", 4000),
            max_output_tokens=_int_env("MAX_OUTPUT_TOKENS", 512),
            max_agent_iterations=_int_env("MAX_AGENT_ITERATIONS", 4),
            request_timeout_seconds=_float_env("REQUEST_TIMEOUT_SECONDS", 25),
            max_concurrent_runs=_int_env("MAX_CONCURRENT_RUNS", 4),
            rate_limit_window_seconds=_int_env("RATE_LIMIT_WINDOW_SECONDS", 60),
            rate_limit_per_session=_int_env("RATE_LIMIT_PER_SESSION", 12),
            rate_limit_per_ip=_int_env("RATE_LIMIT_PER_IP", 40),
            session_ttl_seconds=_int_env("SESSION_TTL_SECONDS", 86400),
            session_cookie_secure=_bool_env("SESSION_COOKIE_SECURE"),
            challenge_flag_secret=os.getenv(
                "CHALLENGE_FLAG_SECRET", "agentshield-w08-local-development-only"
            ).strip() or "agentshield-w08-local-development-only",
        )
