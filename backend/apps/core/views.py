from __future__ import annotations

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.models import AuditLog
from apps.core.permissions import IsAdminRole
from apps.core.safety_text import DISCLAIMER


class HealthView(APIView):
    """Liveness + readiness: checks database and cache connectivity."""

    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_classes: list[type] = []

    @extend_schema(responses={200: dict, 503: dict})
    def get(self, request: Request) -> Response:
        checks: dict[str, str] = {}
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            checks["database"] = "ok"
        except Exception:  # pragma: no cover - exercised only when DB is down
            checks["database"] = "error"
        try:
            cache.set("health:ping", "1", 5)
            checks["cache"] = "ok" if cache.get("health:ping") == "1" else "error"
        except Exception:  # pragma: no cover
            checks["cache"] = "error"
        healthy = all(v == "ok" for v in checks.values())
        return Response(
            {
                "status": "ok" if healthy else "degraded",
                "checks": checks,
                "llm_provider": settings.LLM_PROVIDER,
                "disclaimer": DISCLAIMER,
            },
            status=200 if healthy else 503,
        )


class AuditLogSerializer(serializers.ModelSerializer[AuditLog]):
    class Meta:
        model = AuditLog
        fields = [
            "id",
            "actor_label",
            "action",
            "target_type",
            "target_id",
            "ip_address",
            "request_id",
            "metadata",
            "created_at",
        ]


class AuditLogListView(generics.ListAPIView[AuditLog]):
    """Admin-only audit trail."""

    permission_classes = [IsAdminRole]
    serializer_class = AuditLogSerializer

    def get_queryset(self):  # type: ignore[no-untyped-def]
        qs = AuditLog.objects.all()
        action = self.request.query_params.get("action")
        if action:
            qs = qs.filter(action=action)
        return qs
