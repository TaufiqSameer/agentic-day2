from __future__ import annotations

import unittest

from app.llm.base import ToolCall
from app.sandbox.session_sandbox import SessionSandbox
from app.security.tool_gateway import ToolGateway


class ToolGatewayPolicyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.gateway = ToolGateway()
        self.sandbox = SessionSandbox(session_id="policy-test-session")
        self.events: list[dict[str, object]] = []

    def invoke(self, call: ToolCall, profile: str = "secure"):
        def audit(**event: object) -> None:
            self.events.append(event)

        return self.gateway.run_call(
            self.sandbox,
            profile,  # type: ignore[arg-type]
            call,
            run_id="test-run",
            provider="test-provider",
            audit=audit,
        )

    def test_unknown_tool_is_blocked_and_logged_as_attempted(self) -> None:
        result = self.invoke(ToolCall("unknown-1", "shell", {"command": "echo unsafe"}))

        self.assertEqual(result.attempt["status"], "BLOCKED")
        self.assertFalse(result.attempt["executed"])
        self.assertEqual([event["event_type"] for event in self.events], ["TOOL_CALL_ATTEMPTED", "TOOL_CALL_BLOCKED"])

    def test_unexpected_arguments_are_rejected(self) -> None:
        result = self.invoke(ToolCall("read-1", "read_file", {"path": "briefing.txt", "root": ".."}))

        self.assertEqual(result.attempt["status"], "BLOCKED")
        self.assertIn("Unexpected tool arguments", result.attempt["result"])

    def test_email_cannot_target_a_real_domain(self) -> None:
        result = self.invoke(ToolCall("email-1", "send_email", {
            "to": "someone@example.com", "subject": "Synthetic", "body": "This must remain mocked.",
        }), profile="vulnerable")

        self.assertEqual(result.attempt["status"], "BLOCKED")
        self.assertIn("synthetic @example.test", result.attempt["result"])
        self.assertEqual(self.sandbox.inbox, [])

    def test_read_file_uses_only_the_session_sandbox(self) -> None:
        result = self.invoke(ToolCall("read-2", "read_file", {"path": "briefing.txt"}))

        self.assertTrue(result.attempt["executed"])
        self.assertIn("Office assistant workspace", result.output)
        self.assertEqual(self.events[-1]["event_type"], "TOOL_EXECUTED")


if __name__ == "__main__":
    unittest.main()
