"""Pluggable LLM providers selected with the LLM_PROVIDER env var."""

from __future__ import annotations

from functools import lru_cache

from django.conf import settings

from apps.ai.providers.base import BaseLLMProvider


def build_provider(name: str | None = None) -> BaseLLMProvider:
    name = (name or settings.LLM_PROVIDER or "fake").lower()
    model = settings.LLM_MODEL or None
    if name == "fake":
        from apps.ai.providers.fake import FakeProvider

        return FakeProvider()
    if name == "anthropic":
        from apps.ai.providers.anthropic_provider import AnthropicProvider

        return AnthropicProvider(api_key=settings.ANTHROPIC_API_KEY, model=model)
    if name == "openai":
        from apps.ai.providers.openai_provider import OpenAIProvider

        return OpenAIProvider(api_key=settings.OPENAI_API_KEY, model=model)
    if name == "gemini":
        from apps.ai.providers.gemini_provider import GeminiProvider

        return GeminiProvider(api_key=settings.GEMINI_API_KEY, model=model)
    if name == "ollama":
        from apps.ai.providers.ollama_provider import OllamaProvider

        return OllamaProvider(base_url=settings.OLLAMA_BASE_URL, model=model)
    raise ValueError(f"Unknown LLM_PROVIDER: {name}")


@lru_cache(maxsize=4)
def _cached(name: str) -> BaseLLMProvider:
    return build_provider(name)


def get_provider() -> BaseLLMProvider:
    return _cached(settings.LLM_PROVIDER.lower())


def reset_provider_cache() -> None:
    _cached.cache_clear()
