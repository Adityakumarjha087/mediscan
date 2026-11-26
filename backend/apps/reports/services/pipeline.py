"""Upload -> ingest -> extract -> normalise -> flag -> persist."""

from __future__ import annotations

import time
from dataclasses import dataclass

from django.db import transaction

from apps.ai.providers import get_provider
from apps.ai.providers.base import BaseLLMProvider
from apps.ai.providers.fake import FakeProvider
from apps.ai.safety import find_violations
from apps.ai.types import ExtractedTest, ExtractionError, ExtractionResult, LLMError
from apps.core.logging import get_logger
from apps.medical.normalize import (
    BiomarkerIndex,
    classify,
    convert_to_canonical,
    is_critical,
    reference_range_for,
)
from apps.medical.units import normalize_unit
from apps.reports.models import LabReport, TestResult
from apps.reports.services.ingest import ingest
from apps.reports.storage import load_blob

logger = get_logger("mediscan.pipeline")


@dataclass
class NormalizedResult:
    raw_name: str
    display_name: str
    biomarker_id: int | None
    value_text: str
    unit: str
    value_canonical: float | None
    canonical_unit: str
    ref_low: float | None
    ref_high: float | None
    ref_text: str
    range_source: str
    flag: str
    is_critical: bool


def normalize_test(test: ExtractedTest, index: BiomarkerIndex, sex: str) -> NormalizedResult | None:
    biomarker = index.resolve(test.name)
    unit = normalize_unit(test.unit)
    has_report_range = test.ref_low is not None or test.ref_high is not None
    if biomarker is None:
        if not (unit and has_report_range):
            return None  # most likely a header/noise row
        if find_violations(test.name) or len(test.name) > 60:
            return None  # injected/unsafe text masquerading as a test name
        flag = classify(test.value, test.ref_low, test.ref_high)
        return NormalizedResult(
            raw_name=test.name,
            display_name=test.name.title()[:120],
            biomarker_id=None,
            value_text=test.value_text,
            unit=unit,
            value_canonical=None,
            canonical_unit="",
            ref_low=test.ref_low,
            ref_high=test.ref_high,
            ref_text=test.ref_text,
            range_source="report",
            flag=flag,
            is_critical=False,
        )

    canonical = convert_to_canonical(biomarker, test.value, unit)
    if canonical is None:
        # Unknown unit for this biomarker: keep the reported unit, flag with the printed range.
        flag = classify(test.value, test.ref_low, test.ref_high) if has_report_range else "unknown"
        return NormalizedResult(
            raw_name=test.name,
            display_name=biomarker.name,
            biomarker_id=biomarker.pk,
            value_text=test.value_text,
            unit=unit,
            value_canonical=None,
            canonical_unit="",
            ref_low=test.ref_low,
            ref_high=test.ref_high,
            ref_text=test.ref_text,
            range_source="report" if has_report_range else "",
            flag=flag,
            is_critical=False,
        )

    if has_report_range:
        low = (
            convert_to_canonical(biomarker, test.ref_low, unit)
            if test.ref_low is not None
            else None
        )
        high = (
            convert_to_canonical(biomarker, test.ref_high, unit)
            if test.ref_high is not None
            else None
        )
        source = "report"
    else:
        low, high = reference_range_for(biomarker, sex)
        source = "reference_db"
    canonical = round(canonical, 3)
    return NormalizedResult(
        raw_name=test.name,
        display_name=biomarker.name,
        biomarker_id=biomarker.pk,
        value_text=test.value_text,
        unit=unit or biomarker.canonical_unit,
        value_canonical=canonical,
        canonical_unit=biomarker.canonical_unit,
        ref_low=round(low, 3) if low is not None else None,
        ref_high=round(high, 3) if high is not None else None,
        ref_text=test.ref_text,
        range_source=source,
        flag=classify(canonical, low, high),
        is_critical=is_critical(biomarker, canonical),
    )


def normalize_extraction(extraction: ExtractionResult, sex: str) -> list[NormalizedResult]:
    index = BiomarkerIndex.load()
    results: list[NormalizedResult] = []
    seen: set[str] = set()
    for test in extraction.tests:
        normalized = normalize_test(test, index, sex)
        if normalized is None:
            continue
        key = str(normalized.biomarker_id or normalized.display_name.lower())
        if key in seen:
            continue
        seen.add(key)
        results.append(normalized)
    return results


def extract(
    data: bytes, content_type: str, provider: BaseLLMProvider | None = None
) -> tuple[ExtractionResult, str, str]:
    """Returns (extraction, ingest_method, provider_name)."""
    document = ingest(data, content_type)
    provider = provider or get_provider()
    try:
        extraction = provider.extract_lab_report(document.text, document.images)
        used = provider.name
    except LLMError as exc:
        if provider.name == "fake":
            raise ExtractionError(str(exc)) from exc
        logger.warning("llm_extraction_failed_using_rules", provider=provider.name, error=str(exc))
        extraction = FakeProvider().extract_lab_report(document.text, document.images)
        used = "fake"
    return extraction, document.method, used


def process_report(report: LabReport, provider: BaseLLMProvider | None = None) -> LabReport:
    start = time.perf_counter()
    report.status = LabReport.Status.PROCESSING
    report.error = ""
    report.attempts += 1
    report.save(update_fields=["status", "error", "attempts", "updated_at"])
    try:
        data = load_blob(report.file_path)
        extraction, method, used = extract(data, report.content_type, provider)
        normalized = normalize_extraction(extraction, report.profile.sex)
        if not normalized:
            raise ExtractionError(
                "No lab values were recognised. Try a clearer scan or a PDF with selectable text."
            )
    except Exception as exc:  # never leave a report stuck in "processing"
        if isinstance(exc, ExtractionError):
            message = str(exc)
        else:
            logger.exception("report_pipeline_crashed", report_id=str(report.pk))
            message = "Processing failed unexpectedly. Please try again."
        report.status = LabReport.Status.FAILED
        report.error = message[:500]
        report.processing_ms = int((time.perf_counter() - start) * 1000)
        report.save(update_fields=["status", "error", "processing_ms", "updated_at"])
        logger.info("report_failed", report_id=str(report.pk), error=report.error)
        return report

    with transaction.atomic():
        report.results.all().delete()
        TestResult.objects.bulk_create(
            [
                TestResult(
                    report=report,
                    biomarker_id=n.biomarker_id,
                    raw_name=n.raw_name,
                    display_name=n.display_name,
                    value=n.value_text,
                    unit=n.unit,
                    value_canonical="" if n.value_canonical is None else f"{n.value_canonical:g}",
                    canonical_unit=n.canonical_unit,
                    ref_low=n.ref_low,
                    ref_high=n.ref_high,
                    ref_text=n.ref_text[:64],
                    range_source=n.range_source,
                    flag=n.flag,
                    is_critical=n.is_critical,
                    position=i,
                )
                for i, n in enumerate(normalized)
            ]
        )
        report.insights.all().delete()
        report.report_date = report.report_date or extraction.report_date
        report.lab_name = report.lab_name or extraction.lab_name
        report.extraction_method = f"{method}+{extraction.method}"[:32]
        report.llm_provider = used
        report.raw_text = ""  # not retained: privacy by design (data minimisation)
        report.status = LabReport.Status.COMPLETED
        report.processing_ms = int((time.perf_counter() - start) * 1000)
        report.save()
    logger.info(
        "report_processed",
        report_id=str(report.pk),
        results=len(normalized),
        method=report.extraction_method,
        ms=report.processing_ms,
    )
    return report
