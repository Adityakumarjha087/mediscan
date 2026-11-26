"""Extraction benchmark over randomly generated synthetic reports with ground truth."""

from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Any

from apps.reports.services.ingest import PDF, PNG
from apps.reports.services.pipeline import extract, normalize_extraction
from apps.reports.synthetic import random_report, render_pdf, render_png


@dataclass
class Score:
    expected: int = 0
    found: int = 0
    matched: int = 0
    value_ok: int = 0
    flag_ok: int = 0
    seconds: float = 0.0
    reports: int = 0

    def as_dict(self) -> dict[str, Any]:
        def pct(a: int, b: int) -> float:
            return round(100.0 * a / b, 2) if b else 0.0

        return {
            "reports": self.reports,
            "expected_tests": self.expected,
            "recall_pct": pct(self.matched, self.expected),
            "precision_pct": pct(self.matched, self.found),
            "value_accuracy_pct": pct(self.value_ok, self.matched),
            "flag_accuracy_pct": pct(self.flag_ok, self.matched),
            "avg_ms_per_report": round(1000 * self.seconds / max(self.reports, 1), 1),
        }


def run_benchmark(n_reports: int = 50, seed: int = 7, mode: str = "pdf") -> dict[str, Any]:
    from apps.medical.models import Biomarker

    codes = dict(Biomarker.objects.values_list("pk", "code"))
    rng = random.Random(seed)
    score = Score()
    for _ in range(n_reports):
        synthetic = random_report(rng, n_tests=rng.randint(6, 14))
        pdf = render_pdf(synthetic)
        data, content_type = (pdf, PDF) if mode == "pdf" else (render_png(pdf, dpi=200), PNG)
        start = time.perf_counter()
        extraction, _, _ = extract(data, content_type)
        normalized = normalize_extraction(extraction, synthetic.sex)
        score.seconds += time.perf_counter() - start
        score.reports += 1
        predicted = {codes.get(n.biomarker_id): n for n in normalized if n.biomarker_id}
        score.expected += len(synthetic.truth)
        score.found += len(normalized)
        for truth in synthetic.truth:
            n = predicted.get(str(truth["code"]))
            if n is None:
                continue
            score.matched += 1
            expected_value = float(truth["value"])  # type: ignore[arg-type]
            if n.value_canonical is not None and abs(n.value_canonical - expected_value) <= max(
                0.005 * abs(expected_value), 0.01
            ):
                score.value_ok += 1
            if n.flag == truth["flag"]:
                score.flag_ok += 1
    return {"mode": mode, **score.as_dict()}
