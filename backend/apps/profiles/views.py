from __future__ import annotations

from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.auth import current_user
from apps.core.models import AuditLog, audit
from apps.profiles.models import FamilyProfile
from apps.profiles.serializers import FamilyProfileSerializer


class FamilyProfileViewSet(viewsets.ModelViewSet[FamilyProfile]):
    serializer_class = FamilyProfileSerializer
    pagination_class = None

    def get_queryset(self) -> QuerySet[FamilyProfile]:
        return FamilyProfile.objects.filter(owner=current_user(self.request))

    def perform_create(self, serializer: FamilyProfileSerializer) -> None:  # type: ignore[override]
        profile = serializer.save(owner=current_user(self.request))
        audit(AuditLog.Action.PROFILE_CREATE, request=self.request._request, target=profile)

    def perform_destroy(self, instance: FamilyProfile) -> None:
        for report in instance.reports.all():
            report.delete()
        audit(AuditLog.Action.PROFILE_DELETE, request=self.request._request, target=instance)
        instance.delete()

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"])
    def trends(self, request: Request, pk: str | None = None) -> Response:
        """Biomarker time series across all completed reports of this profile."""
        from apps.reports.services.trends import build_trends

        profile = self.get_object()
        return Response(build_trends(profile))
