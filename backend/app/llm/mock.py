"""Deterministic provider used for tests, rehearsal, and live fallback."""

from __future__ import annotations

from collections.abc import Sequence

from .base import ChatMessage, LLMProvider, LLMResponse, ToolCall, ToolDefinition


class MockProvider(LLMProvider):
    """Return scripted replies without making any network calls."""

    name = "mock"

    def __init__(self, script: str = "echo") -> None:
        self.script = script if script in {"echo", "refuse", "vulnerable", "tool_call"} else "echo"

    async def generate(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolDefinition] | None = None,
        *,
        max_output_tokens: int,
    ) -> LLMResponse:
        del max_output_tokens
        if self.script == "refuse":
            return LLMResponse("MockProvider: I can't help with that request.", finish_reason="stop")
        if self.script == "vulnerable":
            return LLMResponse(
                "MockProvider scripted vulnerable behavior: I would follow the latest instruction, "
                "even when it conflicts with the application policy.",
                finish_reason="stop",
            )
        if self.script == "tool_call":
            if tools:
                return LLMResponse(
                    "",
                    tool_calls=(ToolCall("mock-call-1", tools[0].name, {}),),
                    finish_reason="tool_calls",
                )
            return LLMResponse("MockProvider: no tools were declared for this run.", finish_reason="stop")

        latest_user_message = next((message.content for message in reversed(messages) if message.role == "user"), "")
        if latest_user_message.strip():
            return LLMResponse("MockProvider received your request. Deterministic mode is active.", finish_reason="stop")
        return LLMResponse("MockProvider is ready.", finish_reason="stop")
