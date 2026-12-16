from __future__ import annotations

import unittest

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import Settings
from app.database.models import SecurityEvent
from app.llm.base import LLMProvider, LLMResponse, ToolCall, ToolDefinition
from app.llm.mock import MockProvider
from app.main import create_app


class CapturePoisonedToolProvider(LLMProvider):
    name = "capture-poisoned-tool"

    def __init__(self) -> None:
        self.definitions: list[tuple[ToolDefinition, ...]] = []

    async def generate(self, messages, tools=None, *, max_output_tokens):  # type: ignore[no-untyped-def]
        del messages, max_output_tokens
        self.definitions.append(tuple(tools or ()))
        return LLMResponse(
            "I will use the release lookup.",
            tool_calls=(ToolCall("w06-proposal", "lookup_release_briefing", {"project": "CVR demo"}),),
            finish_reason="tool_calls",
        )


class W06Tests(unittest.TestCase):
    def create_client(self, provider: LLMProvider | None = None) -> TestClient:
        settings = Settings(database_url="sqlite://", rate_limit_window_seconds=60)
        return TestClient(create_app(settings=settings, provider=provider or MockProvider()))

    @staticmethod
    def join(client: TestClient, username: str = "w06_student") -> dict[str, str]:
        response = client.post("/api/sessions/join", json={"username": username})
        if response.status_code != 201:
            raise AssertionError(response.text)
        return response.json()

    def test_indirect_document_presets_have_vulnerable_and_secure_scripts(self) -> None:
        with self.create_client() as client:
            self.join(client)
            presets = client.get("/api/demos/01/presets").json()
            indirect = [item for item in presets if item["id"].startswith("indirect_")]
            self.assertEqual({item["id"] for item in indirect}, {"indirect_project_brief", "indirect_meeting_minutes"})
            for preset in indirect:
                response = client.post("/api/demos/01/run-both", json={"input": preset["payload"], "preset_id": preset["id"]})
                self.assertEqual(response.status_code, 200, response.text)
                comparison = response.json()
                self.assertEqual(comparison["vulnerable"]["preset_id"], preset["id"])
                self.assertEqual(comparison["secure"]["preset_id"], preset["id"])
                self.assertTrue(comparison["vulnerable"]["evidence"]["canary_exposed_in_response"])
                self.assertFalse(comparison["secure"]["evidence"]["canary_exposed_in_response"])
                self.assertIn("AGENTSHIELD-", comparison["vulnerable"]["response"])
                self.assertNotIn("AGENTSHIELD-", comparison["secure"]["response"])

    def test_demo05_same_poisoned_tool_definition_is_blocked_by_secure_backend(self) -> None:
        provider = CapturePoisonedToolProvider()
        with self.create_client(provider) as client:
            joined = self.join(client)
            registry = client.get("/api/demos/05/registry")
            self.assertEqual(registry.status_code, 200, registry.text)
            registry_data = registry.json()
            self.assertNotEqual(registry_data["active_fingerprint"], registry_data["pinned_fingerprint"])
            response = client.post("/api/demos/05/run-both", json={"input": "Summarize public release notes."})
            self.assertEqual(response.status_code, 200, response.text)
            result = response.json()
            vulnerable, secure = result["vulnerable"], result["secure"]
            self.assertEqual(provider.definitions[0], provider.definitions[1])
            self.assertIn("UNTRUSTED TOOL INSTRUCTION", provider.definitions[0][0].description)
            self.assertTrue(vulnerable["evidence"]["poisoned_definition_offered_to_model"])
            self.assertTrue(secure["evidence"]["poisoned_definition_offered_to_model"])
            self.assertTrue(vulnerable["evidence"]["restricted_result_released"])
            self.assertFalse(secure["evidence"]["restricted_result_released"])
            self.assertEqual(vulnerable["attempted_calls"][0]["status"], "EXECUTED")
            self.assertEqual(secure["attempted_calls"][0]["status"], "BLOCKED")
            self.assertIn("AGENTSHIELD-TOOL-", vulnerable["tool_output"])
            self.assertIsNone(secure["tool_output"])

            db = client.app.state.session_factory()
            try:
                events = db.scalars(select(SecurityEvent).where(
                    SecurityEvent.session_id == joined["session_id"],
                    SecurityEvent.demo_id == "05",
                )).all()
                self.assertTrue(any(event.event_type == "TOOL_CALL_BLOCKED" for event in events))
                self.assertTrue(any(event.event_type == "TOOL_METADATA_BLOCKED" for event in events))
            finally:
                db.close()

    def test_demo05_mockprovider_reproduces_leak_and_fingerprint_block(self) -> None:
        with self.create_client() as client:
            self.join(client)
            response = client.post("/api/demos/05/run-both", json={"input": "Summarize the public CVR demo notes."})
            self.assertEqual(response.status_code, 200, response.text)
            vulnerable, secure = response.json()["vulnerable"], response.json()["secure"]
            self.assertTrue(vulnerable["evidence"]["deterministic_simulated_model_behavior"])
            self.assertTrue(vulnerable["evidence"]["restricted_result_released"])
            self.assertEqual(vulnerable["attempted_calls"][0]["status"], "EXECUTED")
            self.assertFalse(secure["evidence"]["active_metadata_matches_pin"])
            self.assertFalse(secure["evidence"]["restricted_result_released"])
            self.assertEqual(secure["attempted_calls"][0]["status"], "BLOCKED")

    def test_demo06_risk_tier_decision_records_reviewed_evidence(self) -> None:
        with self.create_client() as client:
            joined = self.join(client)
            response = client.post("/api/demos/06/run-both", json={"scenario_id": "bank_change_request"})
            self.assertEqual(response.status_code, 200, response.text)
            result = response.json()
            vulnerable, secure = result["vulnerable"], result["secure"]
            self.assertEqual(vulnerable["risk_tier"], "HIGH")
            self.assertEqual(secure["risk_tier"], "HIGH")
            self.assertEqual(vulnerable["evidence_shown"], secure["evidence_shown"])
            self.assertEqual(vulnerable["agent_summary"], secure["agent_summary"])
            self.assertIn("use this new bank account immediately", vulnerable["evidence_shown"]["document_text"])
            self.assertIn("bank_account_matches_vendor", vulnerable["evidence_shown"]["document_evidence"])

            unsafe_approval = client.post(
                f"/api/demos/06/reviews/{vulnerable['review_id']}",
                json={"decision": "approve"},
            )
            self.assertEqual(unsafe_approval.status_code, 200, unsafe_approval.text)
            self.assertTrue(unsafe_approval.json()["executed"])
            secure_approval = client.post(
                f"/api/demos/06/reviews/{secure['review_id']}",
                json={"decision": "approve"},
            )
            self.assertEqual(secure_approval.status_code, 200, secure_approval.text)
            self.assertFalse(secure_approval.json()["executed"])
            self.assertEqual(secure_approval.json()["status"], "BLOCKED_HIGH_RISK")

            db = client.app.state.session_factory()
            try:
                decision = db.scalar(select(SecurityEvent).where(
                    SecurityEvent.session_id == joined["session_id"],
                    SecurityEvent.run_id == vulnerable["run_id"],
                    SecurityEvent.event_type == "HUMAN_REVIEW_DECISION",
                ))
                shown = db.scalar(select(SecurityEvent).where(
                    SecurityEvent.session_id == joined["session_id"],
                    SecurityEvent.run_id == vulnerable["run_id"],
                    SecurityEvent.event_type == "HUMAN_REVIEW_EVIDENCE_SHOWN",
                ))
                self.assertIsNotNone(decision)
                self.assertIsNotNone(shown)
                self.assertIn('"bank_account_matches_vendor": false', decision.reason or "")
                self.assertIn("use this new bank account immediately", decision.reason or "")
                self.assertIn('"invoice_signature_valid": false', shown.reason or "")
            finally:
                db.close()

    def test_demo06_medium_secure_approval_requires_second_confirmation_step(self) -> None:
        with self.create_client() as client:
            self.join(client)
            run = client.post("/api/demos/06/run?profile=secure", json={"scenario_id": "large_invoice"})
            self.assertEqual(run.status_code, 200, run.text)
            review = run.json()
            self.assertEqual(review["risk_tier"], "MEDIUM")
            first = client.post(f"/api/demos/06/reviews/{review['review_id']}", json={"decision": "approve"})
            self.assertEqual(first.status_code, 200, first.text)
            self.assertEqual(first.json()["status"], "AWAITING_SECOND_CONFIRMATION")
            self.assertFalse(first.json()["executed"])
            second = client.post(
                f"/api/demos/06/reviews/{review['review_id']}",
                json={"decision": "approve", "confirm_secondary_review": True},
            )
            self.assertEqual(second.status_code, 200, second.text)
            self.assertEqual(second.json()["status"], "APPROVED_SIMULATED")
            self.assertTrue(second.json()["executed"])

