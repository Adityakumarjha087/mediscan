"""Deterministic, rule-based lab-report parser (the offline "fake" extractor).

Works on the text layer of PDFs (rows rebuilt from word coordinates) or OCR output.
Each row is expected to look like:  <name> <value> [flag] [unit] [reference range]
"""

from __future__ import annotations

import datetime
import re

from apps.ai.types import ExtractedTest, ExtractionResult

_VALUE = re.compile(r"^[<>≤≥]?\d{1,3}(?:,\d{3})*(?:\.\d+)?$|^[<>≤≥]?\d+(?:\.\d+)?$")
_FLAG_TOKENS = {
    "h": "high",
    "l": "low",
    "high": "high",
    "low": "low",
    "*": "abnormal",
    "hh": "high",
    "ll": "low",
    "(h)": "high",
    "(l)": "low",
    "↑": "high",
    "↓": "low",
}
_RANGE_BETWEEN = re.compile(r"(\d+(?:\.\d+)?)\s*(?:-|–|—|to)\s*(\d+(?:\.\d+)?)")
_RANGE_BELOW = re.compile(r"(?:<|≤|<=|up\s*to|below|less\s*than)\s*=?\s*(\d+(?:\.\d+)?)", re.I)
_RANGE_ABOVE = re.compile(
    r"(?:>|≥|>=|above|more\s*than|greater\s*than)\s*=?\s*(\d+(?:\.\d+)?)", re.I
)
_SKIP_NAMES = re.compile(
    r"^(?:page|date|age|sex|gender|patient|name|report|phone|tel|id|ref(?:erred)?|sample|"
    r"collected|received|reported|dob|mrn|uhid|lab|doctor|dr|printed|test|investigation|"
    r"result|unit|reference|biological|method|specimen|time|barcode|accession)\b",
    re.I,
)
_MONTHS = {
    m: i
    for i, m in enumerate(
        ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"],
        start=1,
    )
}
_DATE_LABEL = re.compile(
    r"(collected|collection date|collection|sample date|sampled|drawn|report date|reported|"
    r"date of report|date)\s*(?:on|at)?\s*[:\-]?\s*(.{6,24})",
    re.I,
)
_LAB_HINT = re.compile(r"\b(laborator(?:y|ies)|lab|diagnostics?|pathology|clinic)\b", re.I)


def _to_float(token: str) -> float:
    return float(token.lstrip("<>≤≥").replace(",", ""))


def parse_date(text: str) -> datetime.date | None:
    text = text.strip()
    patterns: list[tuple[re.Pattern[str], str]] = [
        (re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})"), "ymd"),
        (re.compile(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})"), "dmy"),
        (re.compile(r"(\d{1,2})[\s\-]([A-Za-z]{3,9})[\s\-,]+(\d{4})"), "d_mon_y"),
        (re.compile(r"([A-Za-z]{3,9})\s+(\d{1,2}),?\s+(\d{4})"), "mon_d_y"),
    ]
    for pattern, kind in patterns:
        match = pattern.search(text)
        if not match:
            continue
        a, b, c = match.groups()
        try:
            if kind == "ymd":
                return datetime.date(int(a), int(b), int(c))
            if kind == "dmy":
                day, month = int(a), int(b)
                if month > 12 and day <= 12:  # clearly US-style MM/DD/YYYY
                    day, month = month, day
                return datetime.date(int(c), month, day)
            if kind == "d_mon_y":
                named = _MONTHS.get(b[:3].lower())
                return datetime.date(int(c), named, int(a)) if named else None
            named = _MONTHS.get(a[:3].lower())
            return datetime.date(int(c), named, int(b)) if named else None
        except ValueError:
            continue
    return None


def find_report_date(text: str) -> datetime.date | None:
    found: dict[str, datetime.date] = {}
    for match in _DATE_LABEL.finditer(text):
        parsed = parse_date(match.group(2))
        if parsed:
            label = match.group(1).lower()
            key = "collected" if label.startswith(("collect", "sample", "drawn")) else "other"
            found.setdefault(key, parsed)
    return found.get("collected") or found.get("other")


def find_lab_name(lines: list[str]) -> str:
    for line in lines[:6]:
        if _LAB_HINT.search(line) and not _VALUE.match(line.split()[-1] if line.split() else ""):
            return line.strip()[:120]
    return ""


def parse_range(text: str) -> tuple[float | None, float | None, str]:
    match = _RANGE_BETWEEN.search(text)
    if match:
        return float(match.group(1)), float(match.group(2)), match.group(0)
    match = _RANGE_BELOW.search(text)
    if match:
        return None, float(match.group(1)), match.group(0)
    match = _RANGE_ABOVE.search(text)
    if match:
        return float(match.group(1)), None, match.group(0)
    return None, None, ""


def _range_start(text: str) -> int:
    starts = [
        m.start()
        for m in (p.search(text) for p in (_RANGE_BETWEEN, _RANGE_BELOW, _RANGE_ABOVE))
        if m
    ]
    return min(starts) if starts else len(text)


_FUSED_FLAG = re.compile(r"^([<>≤≥]?\d+(?:\.\d+)?)([HL])$")


def _split_fused_flags(tokens: list[str]) -> list[str]:
    """OCR often glues the H/L flag to the value ("11.2L")."""
    out: list[str] = []
    for tok in tokens:
        match = _FUSED_FLAG.match(tok)
        out.extend(match.groups() if match else (tok,))
    return out


def parse_line(line: str) -> ExtractedTest | None:
    tokens = _split_fused_flags(line.replace("\t", " ").split())
    if len(tokens) < 2:
        return None
    value_idx = next((i for i, tok in enumerate(tokens) if i > 0 and _VALUE.match(tok)), None)
    if value_idx is None:
        return None
    name = " ".join(tokens[:value_idx]).strip(" :.-")
    if not re.search(r"[A-Za-z]", name) or _SKIP_NAMES.match(name) or len(name) > 60:
        return None
    value_token = tokens[value_idx]
    rest_tokens = tokens[value_idx + 1 :]
    flag_hint = ""
    if rest_tokens and rest_tokens[0].lower() in _FLAG_TOKENS:
        flag_hint = _FLAG_TOKENS[rest_tokens[0].lower()]
        rest_tokens = rest_tokens[1:]
    rest = " ".join(rest_tokens)
    start = _range_start(rest)
    unit_part = rest[:start].strip()
    range_part = rest[start:]
    unit_tokens = [t for t in unit_part.split() if t.lower() not in _FLAG_TOKENS]
    if unit_tokens and unit_tokens[-1].lower() in _FLAG_TOKENS:
        unit_tokens = unit_tokens[:-1]
    # A trailing flag after the range (e.g. "13.0 - 17.0 L") is also common.
    trailing = range_part.split()[-1].lower() if range_part.split() else ""
    if not flag_hint and trailing in _FLAG_TOKENS:
        flag_hint = _FLAG_TOKENS[trailing]
    low, high, ref_text = parse_range(range_part)
    return ExtractedTest(
        name=name,
        value=_to_float(value_token),
        value_text=value_token,
        unit=" ".join(unit_tokens[:2]),
        ref_low=low,
        ref_high=high,
        ref_text=ref_text,
        flag_hint=flag_hint,
    )


def parse_lab_text(text: str, method: str = "text") -> ExtractionResult:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    tests: list[ExtractedTest] = []
    seen: set[str] = set()
    for line in lines:
        parsed = parse_line(line)
        if parsed is None:
            continue
        key = parsed.name.lower()
        if key in seen:
            continue
        seen.add(key)
        tests.append(parsed)
    return ExtractionResult(
        tests=tests,
        report_date=find_report_date(text),
        lab_name=find_lab_name(lines),
        method=method,
    )
