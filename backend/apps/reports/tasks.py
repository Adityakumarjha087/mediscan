from __future__ import annotations

import datetime

from celery import shared_task
from celery.signals import worker_ready
from django.conf import settings
from django.utils import timezone

from apps.core.logging import get_logger
from apps.reports.models import LabReport

logger = get_logger("mediscan.tasks")


MAX_ATTEMPTS = 3


@shared_task(
    bind=True, max_retries=2, default_retry_delay=10, acks_late=True, reject_on_worker_lost=True
)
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


@shared_task
def requeue_stale_reports() -> dict[str, int]:
    """Recover jobs lost to a worker crash/restart: requeue or fail them, never leave them stuck."""
    cutoff = timezone.now() - datetime.timedelta(minutes=settings.REPORT_STALE_MINUTES)
    stale = LabReport.objects.filter(
        status__in=[LabReport.Status.PENDING, LabReport.Status.PROCESSING], updated_at__lt=cutoff
    )
    requeued = failed = 0
    for report in stale:
        if report.attempts >= MAX_ATTEMPTS:
            report.status = LabReport.Status.FAILED
            report.error = "Processing did not finish after several attempts. Please re-upload."
            report.save(update_fields=["status", "error", "updated_at"])
            failed += 1
        else:
            report.status = LabReport.Status.PENDING
            report.save(update_fields=["status", "updated_at"])
            process_report_task.delay(str(report.pk))
            requeued += 1
    if requeued or failed:
        logger.warning("stale_reports_recovered", requeued=requeued, failed=failed)
    return {"requeued": requeued, "failed": failed}


@worker_ready.connect
def _recover_on_startup(**_: object) -> None:  # pragma: no cover - exercised in docker
    requeue_stale_reports.delay()
