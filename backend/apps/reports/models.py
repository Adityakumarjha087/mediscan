from __future__ import annotations

import hashlib
import secrets
import uuid
from typing import Any

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.encryption import EncryptedJSONField, EncryptedTextField
from apps.profiles.models import FamilyProfile


class LabReport(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey(FamilyProfile, on_delete=models.CASCADE, related_name="reports")
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    original_filename = EncryptedTextField(blank=True)
    content_type = models.CharField(max_length=64)
    file_path = models.CharField(max_length=255, blank=True)  # encrypted blob in MEDIA_ROOT
    file_sha256 = models.CharField(max_length=64, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    error = models.TextField(blank=True)
    report_date = models.DateField(null=True, blank=True)
    lab_name = EncryptedTextField(blank=True)
    extraction_method = models.CharField(max_length=32, blank=True)
    llm_provider = models.CharField(max_length=32, blank=True)
    raw_text = EncryptedTextField(blank=True)
    processing_ms = models.PositiveIntegerField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-report_date", "-created_at"]
        constraints = [
            # Also guards against duplicate concurrent uploads (race-free, DB enforced).
            models.UniqueConstraint(
                fields=["profile", "file_sha256"],
                condition=~models.Q(file_sha256=""),
                name="uniq_report_file_per_profile",
            ),
        ]
        indexes = [models.Index(fields=["status", "updated_at"])]

    def __str__(self) -> str:
        return f"Report {self.pk} ({self.status})"

    @property
    def effective_date(self) -> Any:
        return self.report_date or self.created_at.date()

    def delete(self, *args: Any, **kwargs: Any) -> Any:
        from apps.reports.storage import delete_blob

        if self.file_path:
            delete_blob(self.file_path)
        return super().delete(*args, **kwargs)


class TestResult(models.Model):
    __test__ = False  # not a pytest test class

    class Flag(models.TextChoices):
        LOW = "low", "Low"
        NORMAL = "normal", "Normal"
        HIGH = "high", "High"
        UNKNOWN = "unknown", "Unknown"

    report = models.ForeignKey(LabReport, on_delete=models.CASCADE, related_name="results")
    biomarker = models.ForeignKey(
        "medical.Biomarker", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    raw_name = EncryptedTextField()
    display_name = models.CharField(max_length=120)
    value = EncryptedTextField()  # as reported (string, may include < or >)
    unit = models.CharField(max_length=32, blank=True)
    value_canonical = EncryptedTextField(blank=True)
    canonical_unit = models.CharField(max_length=32, blank=True)
    ref_low = models.FloatField(null=True, blank=True)  # in canonical unit when converted
    ref_high = models.FloatField(null=True, blank=True)
    ref_text = models.CharField(max_length=64, blank=True)
    range_source = models.CharField(max_length=16, blank=True)  # report | reference_db
    flag = models.CharField(max_length=8, choices=Flag.choices, default=Flag.UNKNOWN)
    is_critical = models.BooleanField(default=False)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self) -> str:
        return f"{self.display_name} ({self.flag})"

    @property
    def numeric_value(self) -> float:
        source = self.value_canonical or self.value
        return float(str(source).lstrip("<>≤≥").replace(",", ""))

    @property
    def effective_unit(self) -> str:
        return self.canonical_unit or self.unit


class ResultExplanation(models.Model):
    result = models.ForeignKey(TestResult, on_delete=models.CASCADE, related_name="explanations")
    language = models.CharField(max_length=8)
    text = EncryptedTextField()
    citations = models.JSONField(default=list)
    provider = models.CharField(max_length=32)
    safety_violations = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["result", "language"], name="uniq_explanation_lang"),
        ]

    def __str__(self) -> str:
        return f"Explanation {self.result_id} [{self.language}]"


class ReportInsight(models.Model):
    """Per-language "questions for your doctor" generated from abnormal results."""

    report = models.ForeignKey(LabReport, on_delete=models.CASCADE, related_name="insights")
    language = models.CharField(max_length=8)
    questions = EncryptedJSONField()
    provider = models.CharField(max_length=32)
    safety_violations = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["report", "language"], name="uniq_insight_lang"),
        ]

    def __str__(self) -> str:
        return f"Insight {self.report_id} [{self.language}]"


class ShareLink(models.Model):
    """Read-only, expiring link for a clinician. Only the token hash is stored."""

    report = models.ForeignKey(LabReport, on_delete=models.CASCADE, related_name="share_links")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+"
    )
    token_hash = models.CharField(max_length=64, unique=True)
    token_prefix = models.CharField(max_length=8)
    label = models.CharField(max_length=80, blank=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    view_count = models.PositiveIntegerField(default=0)
    last_viewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Share {self.token_prefix}... for {self.report_id}"

    @staticmethod
    def hash_token(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    @classmethod
    def generate_token(cls) -> str:
        return secrets.token_urlsafe(32)

    @property
    def is_active(self) -> bool:
        return self.revoked_at is None and self.expires_at > timezone.now()
