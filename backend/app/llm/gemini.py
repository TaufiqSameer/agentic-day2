"""Google Gemini adapter using the official Google Gen AI Python SDK."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Any

from google import genai
from google.genai import types

from .base import (
    ChatMessage,
    LLMProvider,
    LLMResponse,
    ProviderConfigurationError,
    ProviderError,
    ToolCall,
    ToolDefinition,
)

logger = logging.getLogger(__name__)


def _http_status_code(error: Exception) -> int | None:
    for attribute in ("code", "status_code"):
        value = getattr(error, attribute, None)
        try:
            if value is not None:
                return int(value)
        except (TypeError, ValueError):
            continue
    return None


def _safe_failure_message(status_code: int | None) -> str:
    if status_code in {400, 401, 403}:
        return (
            f"Gemini rejected the request (HTTP {status_code}). Check that the API key is valid, "
            "the Generative Language API is enabled, and the selected model is available."
        )
    if status_code == 404:
        return "Gemini model was not found (HTTP 404). Check the GEMINI_MODEL setting."
    if status_code == 429:
        return "Gemini quota or rate limit was reached (HTTP 429). Check the project quota and try again later."
    if status_code is not None and status_code >= 500:
        return f"Gemini is temporarily unavailable (HTTP {status_code}). Try again later."
    return "Could not connect to Gemini. Check server network access, API key, model setting, and quota."


class GeminiProvider(LLMProvider):
    """Async Gemini adapter; API-specific parts are normalized at this boundary."""

    name = "gemini"

    def __init__(self, api_key: str, model: str = "gemini-3.5-flash-lite", client: Any | None = None) -> None:
        self.api_key = api_key
        self.model = model
        self._client = client

    async def generate(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolDefinition] | None = None,
        *,
        max_output_tokens: int,
    ) -> LLMResponse:
        if self._client is None:
            if not self.api_key:
                raise ProviderConfigurationError("Gemini is selected, but GEMINI_API_KEY is not configured.")
            self._client = genai.Client(api_key=self.api_key).aio

        system_instruction = "\n\n".join(message.content for message in messages if message.role == "system")
        contents = [self._to_content(message) for message in messages if message.role != "system"]
        if not contents:
            contents = [types.Content(role="user", parts=[types.Part.from_text(text="Hello")])]

        config_values: dict[str, Any] = {"max_output_tokens": max_output_tokens}
        if system_instruction:
            config_values["system_instruction"] = system_instruction
        if tools:
            declarations = [
                types.FunctionDeclaration(
                    name=tool.name,
                    description=tool.description,
                    parameters=dict(tool.parameters),
                )
                for tool in tools
            ]
            config_values["tools"] = [types.Tool(function_declarations=declarations)]

        try:
            response = await self._client.models.generate_content(
                model=self.model,
                contents=contents,
                config=types.GenerateContentConfig(**config_values),
            )
        except ProviderError:
            raise
        except Exception as exc:  # Provider-specific details and credentials must not leak through the API.
            status_code = _http_status_code(exc)
            logger.warning(
                "Gemini request failed (error_type=%s, status=%s).",
                type(exc).__name__,
                status_code if status_code is not None else "unknown",
            )
            raise ProviderError(_safe_failure_message(status_code)) from exc

        text = getattr(response, "text", None) or ""
        normalized_calls: list[ToolCall] = []
        candidates = getattr(response, "candidates", None) or []
        call_number = 0
        for candidate in candidates:
            content = getattr(candidate, "content", None)
            for part in getattr(content, "parts", None) or []:
                function_call = getattr(part, "function_call", None)
                name = getattr(function_call, "name", None) if function_call else None
                if not name:
                    continue
                call_number += 1
                arguments = getattr(function_call, "args", None) or {}
                if hasattr(arguments, "model_dump"):
                    arguments = arguments.model_dump()
                normalized_calls.append(
                    ToolCall(
                        call_id=str(getattr(function_call, "id", None) or f"gemini-call-{call_number}"),
                        name=str(name),
                        arguments=dict(arguments) if isinstance(arguments, dict) else {},
                    )
                )

        finish_reason = None
        if candidates:
            raw_reason = getattr(candidates[0], "finish_reason", None)
            finish_reason = str(getattr(raw_reason, "name", raw_reason)) if raw_reason is not None else None
        return LLMResponse(text=text, tool_calls=tuple(normalized_calls), finish_reason=finish_reason)

    @staticmethod
    def _to_content(message: ChatMessage) -> types.Content:
        role = "model" if message.role == "assistant" else "user"
        parts: list[types.Part] = []
        if message.content:
            parts.append(types.Part.from_text(text=message.content))
        for call in message.tool_calls:
            parts.append(types.Part(function_call=types.FunctionCall(name=call.name, args=call.arguments)))
        if message.role == "tool":
            parts = [
                types.Part.from_function_response(
                    name=message.name or "tool",
                    response={"result": message.content},
                )
            ]
        if not parts:
            parts = [types.Part.from_text(text=" ")]
        return types.Content(role=role, parts=parts)

    async def aclose(self) -> None:
        """Release the SDK's async HTTP client at application shutdown."""
        if self._client is not None:
            close = getattr(self._client, "aclose", None)
            if close is not None:
                await close()
