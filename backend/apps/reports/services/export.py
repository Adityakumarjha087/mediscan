"""Data portability: full-account JSON export and per-report PDF summary."""

from __future__ import annotations

from typing import Any

import pymupdf
from django.utils import timezone

from apps.accounts.models import User
from apps.core.safety_text import DISCLAIMER
from apps.reports.models import LabReport, TestResult


def serialize_result(result: TestResult) -> dict[str, Any]:
    return {
        "test": result.display_name,
        "reported_name": result.raw_name,
        "value": result.value,
        "unit": result.unit,
        "value_canonical": result.value_canonical or None,
        "canonical_unit": result.canonical_unit or None,
        "reference_low": result.ref_low,
        "reference_high": result.ref_high,
        "range_source": result.range_source,
        "flag": result.flag,
        "critical": result.is_critical,
        "explanations": {
            e.language: {"text": e.text, "citations": e.citations}
            for e in result.explanations.all()
        },
    }


def serialize_report(report: LabReport) -> dict[str, Any]:
    return {
        "id": str(report.pk),
        "original_filename": report.original_filename,
        "report_date": report.report_date.isoformat() if report.report_date else None,
        "lab_name": report.lab_name,
        "status": report.status,
        "uploaded_at": report.created_at.isoformat(),
        "results": [serialize_result(r) for r in report.results.prefetch_related("explanations")],
        "doctor_questions": {i.language: i.questions for i in report.insights.all()},
    }


def build_account_export(user: User) -> dict[str, Any]:
    profiles = []
    for profile in user.profiles.all():
        profiles.append(
            {
                "id": profile.pk,
                "display_name": profile.display_name,
                "relationship": profile.relationship,
                "sex": profile.sex,
                "birth_year": profile.birth_year,
                "reports": [serialize_report(r) for r in profile.reports.all()],
            }
        )
    return {
        "exported_at": timezone.now().isoformat(),
        "disclaimer": DISCLAIMER,
        "account": {
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "preferred_language": user.preferred_language,
            "date_joined": user.date_joined.isoformat(),
        },
        "profiles": profiles,
    }


_COLORS = {
    "low": (0.11, 0.39, 0.85),
    "high": (0.85, 0.2, 0.15),
    "normal": (0.1, 0.55, 0.3),
    "unknown": (0.4, 0.4, 0.4),
}


class _PdfWriter:
    def __init__(self) -> None:
        self.doc = pymupdf.open()
        self.page: pymupdf.Page = self.doc.new_page()
        self.y = 50.0

    def ensure(self, height: float) -> None:
        if self.y + height > 800:
            self.page = self.doc.new_page()
            self.y = 50.0

    def text(
        self,
        text: str,
        size: float = 10,
        bold: bool = False,
        color: tuple[float, float, float] = (0, 0, 0),
        x: float = 50,
    ) -> None:
        self.ensure(size + 6)
        self.page.insert_text(
            (x, self.y), text, fontsize=size, fontname="helv" if not bold else "hebo", color=color
        )
        self.y += size + 6

    def box(
        self,
        text: str,
        size: float = 9,
        height: float = 60,
        color: tuple[float, float, float] = (0, 0, 0),
    ) -> None:
        self.ensure(height)
        rect = pymupdf.Rect(50, self.y - size, 545, self.y - size + height)
        self.page.insert_textbox(rect, text, fontsize=size, fontname="helv", color=color)
        self.y += height


def _latin(text: str) -> str:
    return text.replace("–", "-").replace("µ", "u").encode("latin-1", "replace").decode("latin-1")


def build_report_pdf(report: LabReport) -> bytes:
    w = _PdfWriter()
    w.text("MediScan - Lab Report Summary (Educational)", size=16, bold=True)
    w.box(_latin("NOT MEDICAL ADVICE. " + DISCLAIMER), size=9, height=40, color=(0.6, 0.1, 0.1))
    w.text(_latin(f"Profile: {report.profile.display_name}"), bold=True)
    w.text(_latin(f"Report date: {report.effective_date}   Lab: {report.lab_name or '-'}"))
    w.text(f"Generated: {timezone.now():%Y-%m-%d %H:%M} UTC", size=8, color=(0.4, 0.4, 0.4))
    w.y += 6
    w.text("Test", bold=True, x=50)
    w.y -= 16
    for label, x in (("Result", 260), ("Reference", 360), ("Flag", 480)):
        w.page.insert_text((x, w.y), label, fontsize=10, fontname="hebo")
    w.y += 16
    results = list(report.results.prefetch_related("explanations"))
    for r in results:
        w.ensure(16)
        y = w.y
        unit = _latin(r.effective_unit)
        value = r.value_canonical or r.value
        if r.ref_low is not None and r.ref_high is not None:
            ref = f"{r.ref_low:g}-{r.ref_high:g}"
        elif r.ref_high is not None:
            ref = f"< {r.ref_high:g}"
        elif r.ref_low is not None:
            ref = f"> {r.ref_low:g}"
        else:
            ref = "-"
        w.page.insert_text((50, y), _latin(r.display_name)[:40], fontsize=9)
        w.page.insert_text((260, y), f"{value} {unit}", fontsize=9)
        w.page.insert_text((360, y), ref, fontsize=9)
        flag = r.flag.upper() + (" (!)" if r.is_critical else "")
        w.page.insert_text((480, y), flag, fontsize=9, fontname="hebo", color=_COLORS[r.flag])
        w.y += 14
    explained = [
        (r, next((e for e in r.explanations.all() if e.language == "en"), None))
        for r in results
        if r.flag in ("low", "high")
    ]
    if explained:
        w.y += 10
        w.text("Plain-language notes on results outside the range", size=12, bold=True)
        for r, e in explained:
            if e is None:
                continue
            w.text(_latin(r.display_name), bold=True, size=10)
            w.box(_latin(e.text), size=9, height=70)
    insight = report.insights.filter(language="en").first()
    if insight and insight.questions:
        w.y += 6
        w.text("Questions to ask your doctor", size=12, bold=True)
        for q in insight.questions:
            w.box(_latin(f"- {q}"), size=9, height=26)
    data: bytes = w.doc.tobytes()
    w.doc.close()
    return data
