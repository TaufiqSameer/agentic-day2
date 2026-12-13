"""A small per-session sandbox reference for later synthetic tools."""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import uuid4


@dataclass(slots=True)
class SessionSandbox:
    """Empty, isolated state container; tools are added in later milestones."""

    session_id: str
    sandbox_id: str = field(default_factory=lambda: str(uuid4()))
    files: dict[str, str] = field(default_factory=dict)
    inbox: list[dict[str, str]] = field(default_factory=list)
    mock_records: dict[str, dict[str, str]] = field(default_factory=dict)
    knowledge_entries: list[dict[str, str]] = field(default_factory=list)


class SessionSandboxManager:
    """Keep each active session's empty W02 sandbox skeleton separate."""

    def __init__(self) -> None:
        self._by_session: dict[str, SessionSandbox] = {}

    def create(self, session_id: str) -> SessionSandbox:
        sandbox = SessionSandbox(session_id=session_id)
        self._by_session[session_id] = sandbox
        return sandbox

    def get(self, session_id: str) -> SessionSandbox | None:
        return self._by_session.get(session_id)
