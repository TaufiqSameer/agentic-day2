"""FastAPI application and application lifecycle."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api import agents, challenges, demos, evaluations, events, human_review, secret_exposure, sensitive_info, sessions, tool_demo, tool_poisoning
from app.config import Settings
from app.database.database import Base, create_database
from app.database import models as _models  # noqa: F401 - register ORM models before create_all
from app.llm.base import LLMProvider
from app.llm.factory import create_provider
from app.sandbox.session_sandbox import SessionSandboxManager
from app.security.rate_limit import SlidingWindowRateLimiter
from app.security.tool_gateway import ToolGateway
from app.security.synthetic_token_vault import SyntheticTokenVault


def create_app(settings: Settings | None = None, provider: LLMProvider | None = None) -> FastAPI:
    """Build an app instance; injectable settings/providers keep tests isolated."""
    active_settings = settings or Settings.from_env()
    active_provider = provider or create_provider(active_settings)
    engine, session_factory = create_database(active_settings.database_url)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        Base.metadata.create_all(bind=engine)
        yield
        close = getattr(active_provider, "aclose", None)
        if close is not None:
            await close()
        engine.dispose()

    app = FastAPI(
        title="AgentShield API",
        description="AgentShield demonstrations, evidence-based evaluation, and validated challenges.",
        version="0.8.0",
        lifespan=lifespan,
    )
    app.state.settings = active_settings
    app.state.provider = active_provider
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.rate_limiter = SlidingWindowRateLimiter()
    app.state.sandbox_manager = SessionSandboxManager()
    app.state.challenge_sandbox_manager = SessionSandboxManager()
    app.state.tool_gateway = ToolGateway()
    app.state.synthetic_token_vault = SyntheticTokenVault()
    app.state.run_semaphore = asyncio.Semaphore(active_settings.max_concurrent_runs)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type", "Last-Event-ID"],
    )

    app.include_router(sessions.router)
    app.include_router(agents.router)
    app.include_router(events.router)
    app.include_router(demos.router)
    app.include_router(tool_demo.router)
    app.include_router(sensitive_info.router)
    app.include_router(secret_exposure.router)
    app.include_router(tool_poisoning.router)
    app.include_router(human_review.router)
    app.include_router(evaluations.router)
    app.include_router(challenges.router)

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        """Report API availability for the frontend connection indicator."""
        return {"status": "ok", "service": "agentshield-api"}

    return app


app = create_app()
