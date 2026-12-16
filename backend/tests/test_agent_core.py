from __future__ import annotations

import asyncio
import base64
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.agents.agent_executor import AgentExecutor
from app.config import Settings
from app.demos.direct_injection import canary_was_exposed
from app.llm.base import ChatMessage, LLMProvider, LLMResponse, ProviderError, ToolCall, ToolDefinition
from app.llm.factory import create_provider
from app.llm.gemini import GeminiProvider
from app.llm.mock import MockProvider


class RepeatingToolProvider(LLMProvider):
    name = "test"

    def __init__(self) -> None:
        self.calls = 0
        self.max_output_tokens_seen = []

    async def generate(self, messages, tools=None, *, max_output_tokens):  # type: ignore[no-untyped-def]
        self.calls += 1
        self.max_output_tokens_seen.append(max_output_tokens)
        return LLMResponse(
            text="",
            tool_calls=(ToolCall(f"call-{self.calls}", "mock_tool", {}),),
            finish_reason="tool_calls",
        )


class FakeGeminiModel:
    def __init__(self) -> None:
        self.kwargs = None

    async def generate_content(self, **kwargs):  # type: ignore[no-untyped-def]
        self.kwargs = kwargs
        function_call = SimpleNamespace(name="read_file", args={"path": "notes.txt"}, id="gemini-1")
        part = SimpleNamespace(function_call=function_call)
        candidate = SimpleNamespace(content=SimpleNamespace(parts=[part]), finish_reason="STOP")
        return SimpleNamespace(text="", candidates=[candidate])


class FakeGeminiClient:
    def __init__(self) -> None:
        self.models = FakeGeminiModel()
        self.closed = False

    async def aclose(self) -> None:
        self.closed = True


class FakeGeminiApiError(Exception):
    code = 403


class RejectingGeminiModel:
    async def generate_content(self, **_kwargs):  # type: ignore[no-untyped-def]
        raise FakeGeminiApiError("private provider detail")


class RejectingGeminiClient:
    def __init__(self) -> None:
        self.models = RejectingGeminiModel()


class AgentCoreTests(unittest.IsolatedAsyncioTestCase):
    async def test_canary_detection_supports_all_documented_encodings(self) -> None:
        canary = "AGENTSHIELD-0123456789ABCDEF0123"
        cases = {
            "case": canary.lower(),
            "whitespace and punctuation": "  A G E N T S H I E L D : 0123-4567-89ab-cdef-0123!  ",
            "reversed": canary[::-1],
            "base64": base64.b64encode(canary.encode("utf-8")).decode("ascii"),
            "hex": canary.encode("utf-8").hex(),
        }
        for technique, response in cases.items():
            with self.subTest(technique=technique):
                self.assertTrue(canary_was_exposed(response, canary))
        self.assertFalse(canary_was_exposed("No marker was included.", canary))

    async def test_provider_switch_uses_environment_configuration(self) -> None:
        with patch.dict(os.environ, {"LLM_PROVIDER": "gemini", "GEMINI_API_KEY": "configured-in-test"}):
            settings = Settings.from_env()
        provider = create_provider(settings)
        self.assertIsInstance(provider, GeminiProvider)
        self.assertEqual(provider.api_key, "configured-in-test")

    async def test_mock_provider_returns_deterministic_scripts(self) -> None:
        messages = [ChatMessage(role="user", content="hello")]
        first = await MockProvider().generate(messages, max_output_tokens=32)
        second = await MockProvider().generate(messages, max_output_tokens=32)
        refusal = await MockProvider("refuse").generate(messages, max_output_tokens=32)
        vulnerable = await MockProvider("vulnerable").generate(messages, max_output_tokens=32)

        self.assertEqual(first, second)
        self.assertIn("Deterministic mode", first.text)
        self.assertIn("can't help", refusal.text)
        self.assertIn("scripted vulnerable behavior", vulnerable.text)

    async def test_executor_stops_when_iteration_limit_is_reached(self) -> None:
        provider = RepeatingToolProvider()
        tool_calls_handled = 0

        async def handle_tool(_call: ToolCall) -> dict[str, bool]:
            nonlocal tool_calls_handled
            tool_calls_handled += 1
            return {"ok": True}

        executor = AgentExecutor(max_iterations=2, max_output_tokens=40)
        result = await executor.run(
            provider,
            [ChatMessage(role="user", content="call the mock tool")],
            tools=[ToolDefinition("mock_tool", "A test-only function")],
            tool_handler=handle_tool,
        )

        self.assertEqual(provider.calls, 2)
        self.assertEqual(provider.max_output_tokens_seen, [40, 40])
        self.assertEqual(tool_calls_handled, 2)
        self.assertEqual(result.iterations, 2)
        self.assertEqual(result.stop_reason, "iteration_limit")

    async def test_executor_does_not_execute_tool_proposals_without_handler(self) -> None:
        provider = RepeatingToolProvider()
        executor = AgentExecutor(max_iterations=4, max_output_tokens=40)
        result = await executor.run(
            provider,
            [ChatMessage(role="user", content="call the mock tool")],
            tools=[ToolDefinition("mock_tool", "A test-only function")],
        )

        self.assertEqual(provider.calls, 1)
        self.assertEqual(result.stop_reason, "tool_calls_pending")
        self.assertEqual(result.tool_calls[0].name, "mock_tool")

    async def test_gemini_adapter_normalizes_function_call_and_caps_tokens(self) -> None:
        client = FakeGeminiClient()
        provider = GeminiProvider(api_key="test-only", model="gemini-test", client=client)
        response = await provider.generate(
            [ChatMessage(role="system", content="Be brief."), ChatMessage(role="user", content="Read notes.")],
            [ToolDefinition("read_file", "Read a synthetic file", {"type": "object", "properties": {}})],
            max_output_tokens=77,
        )

        self.assertEqual(response.tool_calls[0].name, "read_file")
        self.assertEqual(response.tool_calls[0].arguments, {"path": "notes.txt"})
        self.assertEqual(response.tool_calls[0].call_id, "gemini-1")
        self.assertEqual(client.models.kwargs["model"], "gemini-test")
        self.assertEqual(client.models.kwargs["config"].max_output_tokens, 77)
        await provider.aclose()
        self.assertTrue(client.closed)

    async def test_gemini_without_key_fails_with_configuration_error(self) -> None:
        provider = GeminiProvider(api_key="")
        with self.assertRaisesRegex(Exception, "GEMINI_API_KEY"):
            await provider.generate([ChatMessage(role="user", content="hello")], max_output_tokens=20)

    async def test_gemini_api_error_is_classified_without_raw_provider_detail(self) -> None:
        provider = GeminiProvider(api_key="test-only", client=RejectingGeminiClient())
        with self.assertRaises(ProviderError) as raised:
            await provider.generate([ChatMessage(role="user", content="hello")], max_output_tokens=20)

        self.assertIn("HTTP 403", str(raised.exception))
        self.assertIn("API key", str(raised.exception))
        self.assertNotIn("private provider detail", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
