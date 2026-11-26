"""Safety-wrapped entry points used by the rest of the app."""

from __future__ import annotations

from dataclasses import dataclass

from apps.ai.providers import get_provider
from apps.ai.providers.base import BaseLLMProvider
from apps.ai.providers.fake import FakeProvider
from apps.ai.safety import enforce, enforce_list
from apps.ai.types import ExplainContext, LLMError, QuestionsContext
from apps.core.logging import get_logger

logger = get_logger("mediscan.ai")


@dataclass
class GeneratedText:
    text: str
    provider: str
    violations: list[str]


@dataclass
class GeneratedList:
    items: list[str]
    provider: str
    violations: list[str]


def _with_fallback(provider: BaseLLMProvider | None) -> tuple[BaseLLMProvider, BaseLLMProvider]:
    primary = provider or get_provider()
    return primary, FakeProvider()


def explain_result(ctx: ExplainContext, provider: BaseLLMProvider | None = None) -> GeneratedText:
    primary, fallback = _with_fallback(provider)
    try:
        raw, used = primary.explain(ctx), primary.name
    except LLMError as exc:
        logger.warning("llm_explain_failed_using_fallback", provider=primary.name, error=str(exc))
        raw, used = fallback.explain(ctx), fallback.name
    result = enforce(raw, ctx.language)
    if result.blocked:
        logger.warning("safety_filter_triggered", task="explain", violations=result.violations)
    return GeneratedText(text=result.text, provider=used, violations=result.violations)


def doctor_questions(
    ctx: QuestionsContext, provider: BaseLLMProvider | None = None
) -> GeneratedList:
    primary, fallback = _with_fallback(provider)
    try:
        raw, used = primary.doctor_questions(ctx), primary.name
    except LLMError as exc:
        logger.warning("llm_questions_failed_using_fallback", provider=primary.name, error=str(exc))
        raw, used = fallback.doctor_questions(ctx), fallback.name
    safe, violations = enforce_list(raw, ctx.language)
    if not safe:
        safe = fallback.doctor_questions(ctx)
    if violations:
        logger.warning("safety_filter_triggered", task="questions", violations=violations)
    return GeneratedList(items=safe[:8], provider=used, violations=violations)
