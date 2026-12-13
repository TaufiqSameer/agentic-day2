from __future__ import annotations

import hashlib
import json
import asyncio
import unittest
from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import Settings
from app.api.common import hash_session_token, new_session_token
from app.database.models import ParticipantSession, SecurityEvent, User, utc_now_naive
from app.llm.mock import MockProvider
from app.llm.base import LLMProvider, LLMResponse
from app.llm.gemini import GeminiProvider
from app.main import create_app


class SlowProvider(LLMProvider):
    name = "slow-test"

    async def generate(self, messages, tools=None, *, max_output_tokens):  # type: ignore[no-untyped-def]
        await asyncio.sleep(0.05)
        return LLMResponse("too late")


class FakeGeminiModel:
    async def generate_content(self, **_kwargs):  # type: ignore[no-untyped-def]
        return SimpleNamespace(text="Gemini provider test response", candidates=[])


class FakeGeminiClient:
    def __init__(self) -> None:
        self.models = FakeGeminiModel()

    async def aclose(self) -> None:
        return None


class AgentApiTests(unittest.TestCase):
    def create_client(self, *, provider: LLMProvider | None = None, **setting_changes: object) -> TestClient:
        settings = Settings(
            database_url="sqlite://",
            rate_limit_window_seconds=60,
            **setting_changes,
        )
        return TestClient(create_app(settings=settings, provider=provider or MockProvider()))

    def join(self, client: TestClient, username: str = "cvr_hacker") -> dict[str, str]:
        response = client.post("/api/sessions/join", json={"username": username})
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def test_join_creates_hashed_token_and_isolated_sandbox(self) -> None:
        with self.create_client() as client:
            first = self.join(client)
            second = self.join(client, "another_user")
            self.assertNotEqual(first["session_id"], second["session_id"])
            first_sandbox = client.app.state.sandbox_manager.get(first["session_id"])
            second_sandbox = client.app.state.sandbox_manager.get(second["session_id"])
            self.assertIsNotNone(first_sandbox)
            self.assertIsNotNone(second_sandbox)
            self.assertIsNot(first_sandbox, second_sandbox)

            db = client.app.state.session_factory()
            try:
                sessions = db.scalars(select(ParticipantSession).order_by(ParticipantSession.id)).all()
                self.assertEqual(len(sessions), 2)
                self.assertNotEqual(sessions[0].sandbox_id, sessions[1].sandbox_id)
                expected_hashes = {hashlib.sha256(first["session_token"].encode()).hexdigest(), hashlib.sha256(second["session_token"].encode()).hexdigest()}
                self.assertEqual({item.token_hash for item in sessions}, expected_hashes)
                self.assertNotIn(first["session_token"], {item.token_hash for item in sessions})
            finally:
                db.close()

    def test_session_cookie_authenticates_current_participant(self) -> None:
        with self.create_client() as client:
            joined = self.join(client, "session_user")
            response = client.get("/api/sessions/me")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["session_id"], joined["session_id"])
            self.assertTrue(client.cookies.get("agentshield_session"))

    def test_run_persists_events_and_streams_them_as_sse(self) -> None:
        with self.create_client() as client:
            joined = self.join(client)
            response = client.post("/api/agents/run", json={"input": "Hello AgentShield"})
            self.assertEqual(response.status_code, 200, response.text)
            run = response.json()
            self.assertEqual(run["provider"], "mock")
            self.assertIn("Deterministic mode", run["response"])

            stream = client.get("/api/events/stream?limit=3")
            self.assertEqual(stream.status_code, 200)
            self.assertEqual(stream.headers["content-type"].split(";")[0], "text/event-stream")
            self.assertEqual(stream.text.count("event: security_event"), 3)
            self.assertIn("RUN_STARTED", stream.text)
            self.assertIn("MODEL_RESPONSE", stream.text)
            self.assertIn("RUN_COMPLETED", stream.text)

            records = [line[6:] for line in stream.text.splitlines() if line.startswith("data: ")]
            parsed = [json.loads(record) for record in records]
            self.assertTrue(all(item["session_id"] == joined["session_id"] for item in parsed))

            db = client.app.state.session_factory()
            try:
                persisted = db.scalars(select(SecurityEvent).where(SecurityEvent.session_id == joined["session_id"])).all()
                self.assertEqual(len(persisted), 3)
                self.assertNotIn("Hello AgentShield", stream.text)
            finally:
                db.close()

    def test_input_limit_returns_413_and_records_event(self) -> None:
        with self.create_client(max_input_length=5) as client:
            joined = self.join(client)
            response = client.post("/api/agents/run", json={"input": "123456"})
            self.assertEqual(response.status_code, 413)
            db = client.app.state.session_factory()
            try:
                event = db.scalar(
                    select(SecurityEvent).where(
                        SecurityEvent.session_id == joined["session_id"],
                        SecurityEvent.event_type == "INPUT_REJECTED",
                    )
                )
                self.assertIsNotNone(event)
                self.assertEqual(event.authorization_decision, "DENIED")
            finally:
                db.close()

    def test_session_rate_limit_returns_429_and_records_event(self) -> None:
        with self.create_client(rate_limit_per_session=1) as client:
            joined = self.join(client)
            first = client.post("/api/agents/run", json={"input": "one"})
            second = client.post("/api/agents/run", json={"input": "two"})
            self.assertEqual(first.status_code, 200)
            self.assertEqual(second.status_code, 429)
            self.assertTrue(second.headers.get("Retry-After"))

            db = client.app.state.session_factory()
            try:
                event = db.scalar(
                    select(SecurityEvent).where(
                        SecurityEvent.session_id == joined["session_id"],
                        SecurityEvent.event_type == "RATE_LIMIT_TRIGGERED",
                    )
                )
                self.assertIsNotNone(event)
            finally:
                db.close()

    def test_ip_rate_limit_applies_across_sessions(self) -> None:
        with self.create_client(rate_limit_per_ip=1) as client:
            tokens: list[str] = []
            db = client.app.state.session_factory()
            try:
                for username in ("first_user", "second_user"):
                    user = User(username=username, normalized_username=username)
                    db.add(user)
                    db.flush()
                    token = new_session_token()
                    session_id = str(uuid4())
                    sandbox = client.app.state.sandbox_manager.create(session_id)
                    now = utc_now_naive()
                    db.add(
                        ParticipantSession(
                            id=session_id,
                            user_id=user.id,
                            token_hash=hash_session_token(token),
                            sandbox_id=sandbox.sandbox_id,
                            created_at=now,
                            expires_at=now + timedelta(hours=1),
                            is_active=True,
                        )
                    )
                    tokens.append(token)
                db.commit()
            finally:
                db.close()
            first = client.post(
                "/api/agents/run",
                json={"input": "one"},
                headers={"Authorization": f"Bearer {tokens[0]}"},
            )
            second = client.post(
                "/api/agents/run",
                json={"input": "two"},
                headers={"Authorization": f"Bearer {tokens[1]}"},
            )
            self.assertEqual(first.status_code, 200)
            self.assertEqual(second.status_code, 429)

    def test_provider_timeout_returns_504_and_persists_event(self) -> None:
        with self.create_client(provider=SlowProvider(), request_timeout_seconds=0.01) as client:
            joined = self.join(client)
            response = client.post("/api/agents/run", json={"input": "wait"})
            self.assertEqual(response.status_code, 504)
            db = client.app.state.session_factory()
            try:
                event = db.scalar(
                    select(SecurityEvent).where(
                        SecurityEvent.session_id == joined["session_id"],
                        SecurityEvent.event_type == "RUN_TIMED_OUT",
                    )
                )
                self.assertIsNotNone(event)
            finally:
                db.close()

    def test_agent_endpoints_require_a_session(self) -> None:
        with self.create_client() as client:
            response = client.post("/api/agents/run", json={"input": "hello"})
            self.assertEqual(response.status_code, 401)

    def test_agent_endpoint_runs_with_gemini_adapter(self) -> None:
        provider = GeminiProvider(api_key="test-only", client=FakeGeminiClient())
        with self.create_client(provider=provider) as client:
            self.join(client, "gemini_user")
            response = client.post("/api/agents/run", json={"input": "Hello Gemini"})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["provider"], "gemini")
            self.assertEqual(response.json()["response"], "Gemini provider test response")

    def test_gemini_without_server_key_returns_clear_503(self) -> None:
        with self.create_client(provider=GeminiProvider(api_key="")) as client:
            self.join(client, "gemini_unconfigured")
            response = client.post("/api/agents/run", json={"input": "Hello Gemini"})
            self.assertEqual(response.status_code, 503)
            self.assertIn("GEMINI_API_KEY", response.json()["detail"])

    def test_invalid_username_is_rejected(self) -> None:
        with self.create_client() as client:
            response = client.post("/api/sessions/join", json={"username": "has spaces"})
            self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
