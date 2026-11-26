from __future__ import annotations

from typing import Any

from django.conf import settings
from rest_framework import serializers

from apps.core.safety_text import DISCLAIMER
from apps.medical.models import Biomarker, ReferenceRange
from apps.profiles.models import FamilyProfile
from apps.reports.models import LabReport, ShareLink, TestResult


class TestResultSerializer(serializers.ModelSerializer[TestResult]):
    biomarker_code = serializers.CharField(source="biomarker.code", default=None, read_only=True)
    category = serializers.CharField(source="biomarker.category", default="Other", read_only=True)
    value_canonical = serializers.SerializerMethodField()

    class Meta:
        model = TestResult
        fields = [
            "id",
            "biomarker_code",
            "category",
            "raw_name",
            "display_name",
            "value",
            "unit",
            "value_canonical",
            "canonical_unit",
            "ref_low",
            "ref_high",
            "ref_text",
            "range_source",
            "flag",
            "is_critical",
        ]

    def get_value_canonical(self, obj: TestResult) -> float | None:
        return float(obj.value_canonical) if obj.value_canonical else None


class LabReportListSerializer(serializers.ModelSerializer[LabReport]):
    profile_name = serializers.CharField(source="profile.display_name", read_only=True)
    abnormal_count = serializers.SerializerMethodField()
    result_count = serializers.SerializerMethodField()

    class Meta:
        model = LabReport
        fields = [
            "id",
            "profile",
            "profile_name",
            "original_filename",
            "content_type",
            "status",
            "error",
            "report_date",
            "lab_name",
            "extraction_method",
            "llm_provider",
            "processing_ms",
            "result_count",
            "abnormal_count",
            "created_at",
        ]
        read_only_fields = fields

    def get_abnormal_count(self, obj: LabReport) -> int:
        return sum(1 for r in obj.results.all() if r.flag in ("low", "high"))

    def get_result_count(self, obj: LabReport) -> int:
        return len(obj.results.all())


class LabReportDetailSerializer(LabReportListSerializer):
    results = TestResultSerializer(many=True, read_only=True)
    disclaimer = serializers.SerializerMethodField()

    class Meta(LabReportListSerializer.Meta):
        fields = [*LabReportListSerializer.Meta.fields, "results", "disclaimer"]
        read_only_fields = fields

    def get_disclaimer(self, obj: LabReport) -> str:
        return DISCLAIMER


class UploadSerializer(serializers.Serializer[dict[str, Any]]):
    file = serializers.FileField()
    profile = serializers.PrimaryKeyRelatedField(queryset=FamilyProfile.objects.none())
    report_date = serializers.DateField(required=False, allow_null=True)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request is not None and request.user.is_authenticated:
            self.fields["profile"].queryset = FamilyProfile.objects.filter(  # type: ignore[attr-defined]
                owner=request.user
            )

    def validate_file(self, value: Any) -> Any:
        if value.size > settings.MAX_UPLOAD_BYTES:
            raise serializers.ValidationError(
                f"File is too large (max {settings.MAX_UPLOAD_BYTES // (1024 * 1024)} MB)."
            )
        if value.size == 0:
            raise serializers.ValidationError("File is empty.")
        return value


class ShareCreateSerializer(serializers.Serializer[dict[str, Any]]):
    expires_in_hours = serializers.IntegerField(min_value=1, default=72)
    label = serializers.CharField(  # type: ignore[assignment]
        max_length=80, required=False, allow_blank=True
    )

    def validate_expires_in_hours(self, value: int) -> int:
        if value > settings.SHARE_LINK_MAX_HOURS:
            raise serializers.ValidationError(
                f"Links can last at most {settings.SHARE_LINK_MAX_HOURS} hours."
            )
        return value


class ShareLinkSerializer(serializers.ModelSerializer[ShareLink]):
    is_active = serializers.BooleanField(read_only=True)

    class Meta:
        model = ShareLink
        fields = [
            "id",
            "label",
            "token_prefix",
            "expires_at",
            "revoked_at",
            "view_count",
            "last_viewed_at",
            "created_at",
            "is_active",
        ]
        read_only_fields = fields


class ReferenceRangeSerializer(serializers.ModelSerializer[ReferenceRange]):
    class Meta:
        model = ReferenceRange
        fields = ["id", "sex", "low", "high", "source"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        low = attrs.get("low", getattr(self.instance, "low", None))
        high = attrs.get("high", getattr(self.instance, "high", None))
        if low is not None and high is not None and low >= high:
            raise serializers.ValidationError("low must be smaller than high")
        return attrs


class BiomarkerSerializer(serializers.ModelSerializer[Biomarker]):
    ranges = ReferenceRangeSerializer(many=True, read_only=True)
    conversions = serializers.SerializerMethodField()

    class Meta:
        model = Biomarker
        fields = [
            "id",
            "code",
            "name",
            "category",
            "canonical_unit",
            "aliases",
            "names_i18n",
            "critical_low",
            "critical_high",
            "source_url",
            "ranges",
            "conversions",
        ]

    def get_conversions(self, obj: Biomarker) -> list[dict[str, Any]]:
        return [
            {"from_unit": c.from_unit, "factor": c.factor, "offset": c.offset}
            for c in obj.conversions.all()
        ]
