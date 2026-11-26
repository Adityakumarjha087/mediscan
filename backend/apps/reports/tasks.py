from __future__ import annotations

from celery import shared_task

from apps.core.logging import get_logger
from apps.reports.models import LabReport

logger = get_logger("mediscan.tasks")


@shared_task(bind=True, max_retries=2, default_retry_delay=10, acks_late=True)
def process_report_task(self, report_id: str) -> str:  # type: ignore[no-untyped-def]
    from apps.reports.services.insights import ensure_insights
    from apps.reports.services.pipeline import process_report

    report = LabReport.objects.select_related("profile").filter(pk=report_id).first()
    if report is None:
        logger.warning("report_missing", report_id=report_id)
        return "missing"
    report = process_report(report)
    if report.status == LabReport.Status.COMPLETED:
        language = report.profile.owner.preferred_language or "en"
        ensure_insights(report, language)
    return str(report.status)


@shared_task
def generate_insights_task(report_id: str, language: str) -> str:
    from apps.reports.services.insights import ensure_insights

    report = LabReport.objects.filter(pk=report_id, status=LabReport.Status.COMPLETED).first()
    if report is None:
        return "missing"
    ensure_insights(report, language)
    return "ok"
