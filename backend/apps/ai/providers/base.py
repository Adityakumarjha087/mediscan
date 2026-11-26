"""Provider interface. Concrete providers implement `complete`; task methods build prompts."""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from typing import Any

from apps.ai import prompts
from apps.ai.parsing import parse_date, parse_range
from apps.ai.types import (
    ExplainContext,
    ExtractedTest,
    ExtractionResult,
    ImageInput,
    LLMError,
    QuestionsContext,
)


class BaseLLMProvider(ABC):
    name: str = "base"
    model: str = ""
    supports_vision: bool = False

    @abstractmethod
    def complete(
        self,
        *,
        system: str,
        user: str,
        images: list[ImageInput] | None = None,
        json_schema: dict[str, Any] | None = None,
        max_tokens: int = 2048,
    ) -> str:
        """Return the model's text (a JSON string when json_schema is given)."""

    # ---- tasks ----------------------------------------------------------------
    def extract_lab_report(self, text: str, images: list[ImageInput]) -> ExtractionResult:
        use_images = images if (self.supports_vision and images) else None
        if not text.strip() and not use_images:
            raise LLMError(f"{self.name} cannot read images and the document has no text")
        raw = self.complete(
            system=prompts.EXTRACTION_SYSTEM,
            user=prompts.extraction_user_prompt(text),
            images=use_images,
            json_schema=prompts.EXTRACTION_SCHEMA,
            max_tokens=8000,
        )
        data = parse_json(raw)
        tests: list[ExtractedTest] = []
        for row in data.get("tests", []) or []:
            try:
                value = float(row["value"])
            except (KeyError, TypeError, ValueError):
                continue
            ref_text = str(row.get("reference_range") or "")
            low, high, _ = parse_range(ref_text)
            tests.append(
                ExtractedTest(
                    name=str(row.get("name", "")).strip(),
                    value=value,
                    value_text=f"{value:g}",
                    unit=str(row.get("unit") or "").strip(),
                    ref_low=low,
                    ref_high=high,
                    ref_text=ref_text,
                )
            )
        report_date = parse_date(str(data.get("report_date") or ""))
        return ExtractionResult(
            tests=[t for t in tests if t.name],
            report_date=report_date,
            lab_name=str(data.get("lab_name") or "")[:120],
            method="vision-llm" if use_images else "text-llm",
        )

    def explain(self, ctx: ExplainContext) -> str:
        return self.complete(
            system=prompts.explanation_system_prompt(ctx.language),
            user=prompts.explanation_user_prompt(ctx),
            max_tokens=1200,
        ).strip()

    def doctor_questions(self, ctx: QuestionsContext) -> list[str]:
        raw = self.complete(
            system=prompts.questions_system_prompt(ctx.language),
            user=prompts.questions_user_prompt(ctx),
            json_schema=prompts.QUESTIONS_SCHEMA,
            max_tokens=1200,
        )
        data = parse_json(raw)
        return [str(q) for q in data.get("questions", []) if str(q).strip()]


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.M)


def parse_json(raw: str) -> dict[str, Any]:
    text = _FENCE.sub("", raw.strip())
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            raise LLMError("Provider returned non-JSON output") from None
        try:
            data = json.loads(match.group(0))
        except json.JSONDecodeError as exc:
            raise LLMError("Provider returned malformed JSON") from exc
    if not isinstance(data, dict):
        raise LLMError("Provider JSON must be an object")
    return data
