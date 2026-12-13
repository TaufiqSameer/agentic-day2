"""Common typed message and response shapes for all LLM providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

MessageRole = Literal["system", "user", "assistant", "tool"]


@dataclass(frozen=True, slots=True)
class ToolCall:
    """Normalized function call proposed by a provider."""

    call_id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ToolDefinition:
    """Provider-neutral JSON schema for a callable tool."""

    name: str
    description: str
    parameters: Mapping[str, Any] = field(default_factory=lambda: {"type": "object", "properties": {}})


@dataclass(frozen=True, slots=True)
class ChatMessage:
    """A single message in a provider-neutral conversation."""

    role: MessageRole
    content: str = ""
    name: str | None = None
    tool_calls: tuple[ToolCall, ...] = ()


@dataclass(frozen=True, slots=True)
class LLMResponse:
    """Text and normalized tool calls returned by a provider."""

    text: str
    tool_calls: tuple[ToolCall, ...] = ()
    finish_reason: str | None = None


class ProviderError(RuntimeError):
    """Base class for safe, provider-independent errors."""


class ProviderConfigurationError(ProviderError):
    """Raised when a provider is selected without required configuration."""


class LLMProvider(ABC):
    """The interface used by agents; provider details stay behind adapters."""

    name: str

    @abstractmethod
    async def generate(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolDefinition] | None = None,
        *,
        max_output_tokens: int,
    ) -> LLMResponse:
        """Generate one bounded response and normalize all tool calls."""
