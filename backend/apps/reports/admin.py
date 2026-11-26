from django.contrib import admin

from apps.reports.models import LabReport, ShareLink


@admin.register(LabReport)
class LabReportAdmin(admin.ModelAdmin):
    """Health values are intentionally not displayed in the admin (least privilege)."""

    list_display = [
        "id",
        "status",
        "report_date",
        "extraction_method",
        "llm_provider",
        "created_at",
    ]
    list_filter = ["status", "llm_provider"]
    fields = [
        "status",
        "error",
        "report_date",
        "extraction_method",
        "llm_provider",
        "processing_ms",
    ]
    readonly_fields = [
        "status",
        "error",
        "report_date",
        "extraction_method",
        "llm_provider",
        "processing_ms",
    ]


@admin.register(ShareLink)
class ShareLinkAdmin(admin.ModelAdmin):
    list_display = ["id", "report", "token_prefix", "expires_at", "revoked_at", "view_count"]
    readonly_fields = ["token_hash", "token_prefix"]
