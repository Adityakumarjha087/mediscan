from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from typing import Any


class ExtractionError(Exception):
    """The document could not be turned into structured lab results."""


class LLMError(Exception):
    """A provider call failed or returned unusable output."""


@dataclass
class ImageInput:
    data: bytes
    media_type: str  # image/png | image/jpeg


@dataclass
class ExtractedTest:
    name: str
    value: float
    value_text: str
    unit: str = ""
    ref_low: float | None = None
    ref_high: float | None = None
    ref_text: str = ""
    flag_hint: str = ""


@dataclass
class ExtractionResult:
    tests: list[ExtractedTest]
    report_date: datetime.date | None = None
    lab_name: str = ""
    method: str = "text"


@dataclass
class ExplainContext:
    language: str
    biomarker_name: str
    value: float
    unit: str
    flag: str
    ref_low: float | None
    ref_high: float | None
    is_critical: bool
    chunks: list[Any] = field(default_factory=list)  # list[RetrievedChunk]

    def range_text(self) -> str:
        if self.ref_low is not None and self.ref_high is not None:
            return f"{_fmt(self.ref_low)}–{_fmt(self.ref_high)} {self.unit}".strip()
        if self.ref_high is not None:
            return f"< {_fmt(self.ref_high)} {self.unit}".strip()
        if self.ref_low is not None:
            return f"> {_fmt(self.ref_low)} {self.unit}".strip()
        return "not available"


@dataclass
class AbnormalFinding:
    name: str
    value: float
    unit: str
    flag: str
    is_critical: bool = False


@dataclass
class QuestionsContext:
    language: str
    findings: list[AbnormalFinding]


def _fmt(value: float) -> str:
    return f"{value:g}"
