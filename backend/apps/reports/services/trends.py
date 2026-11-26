from __future__ import annotations

from typing import Any

from apps.profiles.models import FamilyProfile
from apps.reports.models import LabReport, TestResult


def build_trends(profile: FamilyProfile) -> dict[str, Any]:
    results = TestResult.objects.filter(
        report__profile=profile, report__status=LabReport.Status.COMPLETED, biomarker__isnull=False
    ).select_related("biomarker", "report")
    series: dict[str, dict[str, Any]] = {}
    for result in results:
        biomarker = result.biomarker
        assert biomarker is not None
        if not result.value_canonical:
            continue
        entry = series.setdefault(
            biomarker.code,
            {
                "code": biomarker.code,
                "name": biomarker.name,
                "category": biomarker.category,
                "unit": biomarker.canonical_unit,
                "ref_low": result.ref_low,
                "ref_high": result.ref_high,
                "points": [],
            },
        )
        entry["points"].append(
            {
                "date": result.report.effective_date.isoformat(),
                "value": result.numeric_value,
                "flag": result.flag,
                "report_id": str(result.report_id),
            }
        )
    biomarkers = []
    for entry in series.values():
        points = sorted(entry["points"], key=lambda p: p["date"])
        entry["points"] = points
        entry["latest_flag"] = points[-1]["flag"]
        first, last = points[0]["value"], points[-1]["value"]
        entry["change_pct"] = (
            round((last - first) / first * 100, 1) if len(points) > 1 and first else None
        )
        biomarkers.append(entry)
    biomarkers.sort(key=lambda e: (-len(e["points"]), e["category"], e["name"]))
    return {"profile_id": profile.pk, "biomarkers": biomarkers}
