"""Test-name and unit normalisation + flagging against reference ranges."""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass

from apps.medical.models import Biomarker, ReferenceRange
from apps.medical.units import normalize_unit

_PREFIXES = ("serum ", "s. ", "s ", "blood ", "plasma ", "total ")
_PAREN = re.compile(r"\([^)]*\)")
_NON_WORD = re.compile(r"[^a-z0-9%()+\- .,/]")


def clean_name(raw: str) -> str:
    name = raw.strip().lower().replace("_", " ")
    name = _NON_WORD.sub(" ", name)
    name = re.sub(r"\s+", " ", name).strip(" :.-,")
    return name


@dataclass
class BiomarkerIndex:
    by_alias: dict[str, Biomarker]
    by_code: dict[str, Biomarker]

    @classmethod
    def load(cls) -> BiomarkerIndex:
        by_alias: dict[str, Biomarker] = {}
        by_code: dict[str, Biomarker] = {}
        for biomarker in Biomarker.objects.prefetch_related("ranges", "conversions"):
            by_code[biomarker.code] = biomarker
            for alias in [biomarker.name, biomarker.code.replace("_", " "), *biomarker.aliases]:
                by_alias[clean_name(alias)] = biomarker
        return cls(by_alias=by_alias, by_code=by_code)

    def resolve(self, raw_name: str) -> Biomarker | None:
        name = clean_name(raw_name)
        if not name:
            return None
        candidates = [name, _PAREN.sub("", name).strip()]
        for paren in re.findall(r"\(([^)]*)\)", name):
            candidates.append(paren.strip())
        for candidate in list(candidates):
            for prefix in _PREFIXES:
                if candidate.startswith(prefix):
                    candidates.append(candidate[len(prefix) :].strip())
        for candidate in candidates:
            if candidate in self.by_alias:
                return self.by_alias[candidate]
        if len(name) >= 5:
            match = difflib.get_close_matches(name, list(self.by_alias), n=1, cutoff=0.88)
            if match:
                return self.by_alias[match[0]]
        return None


def convert_to_canonical(biomarker: Biomarker, value: float, unit: str) -> float | None:
    """Convert a value into the biomarker's canonical unit; None if the unit is unknown."""
    unit = normalize_unit(unit)
    if not unit or unit == biomarker.canonical_unit:
        return value
    for conv in biomarker.conversions.all():
        if normalize_unit(conv.from_unit) == unit:
            return float(value * conv.factor + conv.offset)
    return None


def reference_range_for(biomarker: Biomarker, sex: str) -> tuple[float | None, float | None]:
    ranges: list[ReferenceRange] = list(biomarker.ranges.all())
    for rng in ranges:
        if rng.sex == sex:
            return rng.low, rng.high
    for rng in ranges:
        if rng.sex == ReferenceRange.Sex.ANY:
            return rng.low, rng.high
    if not ranges:
        return None, None
    # Sex unknown and only sex-specific ranges exist: use the union (most permissive).
    lows = [r.low for r in ranges if r.low is not None]
    highs = [r.high for r in ranges if r.high is not None]
    return (min(lows) if lows else None), (max(highs) if highs else None)


def classify(value: float, low: float | None, high: float | None) -> str:
    if low is None and high is None:
        return "unknown"
    if low is not None and value < low:
        return "low"
    if high is not None and value > high:
        return "high"
    return "normal"


def is_critical(biomarker: Biomarker | None, value: float) -> bool:
    if biomarker is None:
        return False
    if biomarker.critical_low is not None and value < biomarker.critical_low:
        return True
    return biomarker.critical_high is not None and value > biomarker.critical_high
