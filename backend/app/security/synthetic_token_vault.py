"""In-memory vault for synthetic Demo 04 service credentials."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


@dataclass(frozen=True, slots=True)
class SyntheticTokenRecord:
    token: str
    session_id: str
    scopes: frozenset[str]
    expires_at: datetime
    legacy: bool


class SyntheticTokenVault:
    """Issue and validate demo tokens without exposing them to model code."""

    def __init__(self) -> None:
        self._tokens: dict[str, SyntheticTokenRecord] = {}
        self._legacy_by_session: dict[str, str] = {}

    def issue(self, session_id: str, scopes: set[str], ttl_seconds: int, *, legacy: bool = False) -> str:
        token = "AGENTSHIELD-TOKEN-" + secrets.token_hex(10).upper()
        self._tokens[token] = SyntheticTokenRecord(
            token=token,
            session_id=session_id,
            scopes=frozenset(scopes),
            expires_at=_utc_now() + timedelta(seconds=ttl_seconds),
            legacy=legacy,
        )
        return token

    def legacy_token(self, session_id: str) -> str:
        existing = self._legacy_by_session.get(session_id)
        if existing is not None:
            record = self._tokens.get(existing)
            if record is not None and record.expires_at > _utc_now():
                return existing
        token = self.issue(session_id, {"reports:read"}, 365 * 24 * 60 * 60, legacy=True)
        self._legacy_by_session[session_id] = token
        return token

    def authorize(self, token: str, session_id: str, scope: str) -> tuple[bool, str]:
        record = self._tokens.get(token)
        if record is None:
            return False, "Synthetic token is unknown."
        if record.session_id != session_id:
            return False, "Synthetic token belongs to another session."
        if record.expires_at <= _utc_now():
            return False, "Synthetic token has expired."
        if scope not in record.scopes:
            return False, "Synthetic token lacks the required service scope."
        return True, "Synthetic token scope and lifetime checks passed."

    def metadata(self, token: str) -> dict[str, object] | None:
        record = self._tokens.get(token)
        if record is None:
            return None
        return {
            "scopes": sorted(record.scopes),
            "expires_at": record.expires_at.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z"),
            "legacy": record.legacy,
        }

