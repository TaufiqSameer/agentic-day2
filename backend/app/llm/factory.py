"""Create a provider based only on environment-backed settings."""

from __future__ import annotations

from app.config import Settings

from .base import LLMProvider
from .gemini import GeminiProvider
from .mock import MockProvider


def create_provider(settings: Settings) -> LLMProvider:
    if settings.provider == "mock":
        return MockProvider(script=settings.mock_script)
    if settings.provider == "gemini":
        return GeminiProvider(api_key=settings.gemini_api_key, model=settings.gemini_model)
    raise ValueError(f"Unsupported LLM provider: {settings.provider}")
