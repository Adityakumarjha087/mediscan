from __future__ import annotations

import datetime
import hashlib

from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.ai.languages import SUPPORTED_LANGUAGES, normalize_language
from apps.core.auth import current_user
from apps.core.models import AuditLog, audit
from apps.core.permissions import ReadOnlyOrAdminRole
from apps.core.safety_text import DISCLAIMER, DISCLAIMERS_BY_LANGUAGE
from apps.medical.models import Biomarker, ReferenceRange
from apps.reports import serializers as s
from apps.reports.models import LabReport, ShareLink
from apps.reports.services.export import build_report_pdf
from apps.reports.services.ingest import sniff_content_type
from apps.reports.services.insights import ensure_insights
from apps.reports.storage import delete_blob, save_blob
from apps.reports.tasks import process_report_task


def _enqueue(report: LabReport) -> None:
    report_id = str(report.pk)
    transaction.on_commit(lambda: process_report_task.delay(report_id))


class LabReportViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet[LabReport],
):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self) -> QuerySet[LabReport]:
        qs = (
            LabReport.objects.filter(profile__owner=current_user(self.request))
            .select_related("profile")
            .prefetch_related("results__biomarker")
        )
        profile = self.request.query_params.get("profile")
        if profile and profile.isdigit():
            qs = qs.filter(profile_id=int(profile))
        return qs

    def get_serializer_class(self):  # type: ignore[no-untyped-def]
        if self.action == "retrieve":
            return s.LabReportDetailSerializer
        if self.action == "create":
            return s.UploadSerializer
        return s.LabReportListSerializer

    def get_throttles(self):  # type: ignore[no-untyped-def]
        if self.action == "create":
            self.throttle_scope = "upload"
        elif self.action == "insights":
            self.throttle_scope = "insights"
        return super().get_throttles()

    @extend_schema(
        request={"multipart/form-data": s.UploadSerializer},
        responses={202: s.LabReportListSerializer},
    )
    def create(self, request: Request) -> Response:
        serializer = s.UploadSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        upload = serializer.validated_data["file"]
        data = upload.read()
        content_type = sniff_content_type(data)
        if content_type is None:
            raise ValidationError({"file": ["Only PDF, PNG or JPEG files are supported."]})
        profile = serializer.validated_data["profile"]
        digest = hashlib.sha256(data).hexdigest()

        def duplicate(existing_id: object) -> Response:
            return Response(
                {
                    "error": {
                        "code": "duplicate",
                        "message": "This file was already uploaded.",
                        "report_id": str(existing_id),
                    }
                },
                status=status.HTTP_409_CONFLICT,
            )

        existing = LabReport.objects.filter(profile=profile, file_sha256=digest).first()
        if existing is not None:
            return duplicate(existing.pk)
        blob = save_blob(data)
        try:
            with transaction.atomic():
                report = LabReport.objects.create(
                    profile=profile,
                    uploaded_by=current_user(request),
                    original_filename=(upload.name or "report")[:200],
                    content_type=content_type,
                    file_path=blob,
                    file_sha256=digest,
                    report_date=serializer.validated_data.get("report_date"),
                )
        except IntegrityError:  # lost a race with a concurrent identical upload
            delete_blob(blob)
            winner = LabReport.objects.get(profile=profile, file_sha256=digest)
            return duplicate(winner.pk)
        audit(
            AuditLog.Action.REPORT_UPLOAD,
            request=request._request,
            target=report,
            content_type=content_type,
            size=len(data),
        )
        _enqueue(report)
        report.refresh_from_db()
        return Response(s.LabReportListSerializer(report).data, status=status.HTTP_202_ACCEPTED)

    def retrieve(self, request: Request, *args: object, **kwargs: object) -> Response:
        report = self.get_object()
        audit(AuditLog.Action.REPORT_VIEW, request=request._request, target=report)
        return Response(s.LabReportDetailSerializer(report).data)

    def perform_destroy(self, instance: LabReport) -> None:
        audit(AuditLog.Action.REPORT_DELETE, request=self.request._request, target=instance)
        instance.delete()

    @extend_schema(request=None, responses={202: s.LabReportListSerializer})
    @action(detail=True, methods=["post"])
    def reprocess(self, request: Request, pk: str | None = None) -> Response:
        report = self.get_object()
        report.status = LabReport.Status.PENDING
        report.save(update_fields=["status", "updated_at"])
        _enqueue(report)
        return Response(s.LabReportListSerializer(report).data, status=status.HTTP_202_ACCEPTED)

    @extend_schema(
        parameters=[OpenApiParameter("lang", str, enum=list(SUPPORTED_LANGUAGES))],
        responses={200: dict},
    )
    @action(detail=True, methods=["get"])
    def insights(self, request: Request, pk: str | None = None) -> Response:
        """Plain-language explanations (RAG-grounded, cited) + questions for your doctor."""
        report = self.get_object()
        if report.status != LabReport.Status.COMPLETED:
            raise ValidationError({"report": ["Report has not finished processing."]})
        language = normalize_language(request.query_params.get("lang"))
        payload = ensure_insights(report, language)
        payload["disclaimer"] = DISCLAIMERS_BY_LANGUAGE[language]
        return Response(payload)

    @extend_schema(responses={(200, "application/pdf"): bytes})
    @action(detail=True, methods=["get"])
    def export(self, request: Request, pk: str | None = None) -> HttpResponse:
        report = self.get_object()
        if report.status != LabReport.Status.COMPLETED:
            raise ValidationError({"report": ["Report has not finished processing."]})
        ensure_insights(report, "en", only_abnormal=True)
        audit(AuditLog.Action.REPORT_EXPORT, request=request._request, target=report)
        response = HttpResponse(build_report_pdf(report), content_type="application/pdf")
        name = f"mediscan-report-{report.effective_date}.pdf"
        response["Content-Disposition"] = f'attachment; filename="{name}"'
        return response

    @extend_schema(request=s.ShareCreateSerializer, responses={200: s.ShareLinkSerializer})
    @action(detail=True, methods=["get", "post"])
    def shares(self, request: Request, pk: str | None = None) -> Response:
        report = self.get_object()
        if request.method == "GET":
            return Response(s.ShareLinkSerializer(report.share_links.all(), many=True).data)
        serializer = s.ShareCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token = ShareLink.generate_token()
        link = ShareLink.objects.create(
            report=report,
            created_by=current_user(request),
            token_hash=ShareLink.hash_token(token),
            token_prefix=token[:8],
            label=serializer.validated_data.get("label", ""),
            expires_at=timezone.now()
            + datetime.timedelta(hours=serializer.validated_data["expires_in_hours"]),
        )
        audit(
            AuditLog.Action.SHARE_CREATE,
            request=request._request,
            target=link,
            hours=serializer.validated_data["expires_in_hours"],
        )
        data = dict(s.ShareLinkSerializer(link).data)
        data["token"] = token  # shown once; only the hash is stored
        data["path"] = f"/share/{token}"
        return Response(data, status=status.HTTP_201_CREATED)


class ShareRevokeView(APIView):
    @extend_schema(request=None, responses={204: None})
    def delete(self, request: Request, pk: int) -> Response:
        link = ShareLink.objects.filter(pk=pk, report__profile__owner=current_user(request)).first()
        if link is None:
            raise NotFound()
        if link.revoked_at is None:
            link.revoked_at = timezone.now()
            link.save(update_fields=["revoked_at"])
            audit(AuditLog.Action.SHARE_REVOKE, request=request._request, target=link)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PublicShareView(APIView):
    """Anonymous, read-only view of a shared report for a clinician."""

    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_scope = "share_public"

    @extend_schema(responses={200: dict})
    def get(self, request: Request, token: str) -> Response:
        link = (
            ShareLink.objects.select_related("report__profile")
            .filter(token_hash=ShareLink.hash_token(token))
            .first()
        )
        if link is None or not link.is_active:
            raise NotFound("This link is invalid or has expired.")
        ShareLink.objects.filter(pk=link.pk).update(
            view_count=link.view_count + 1, last_viewed_at=timezone.now()
        )
        audit(AuditLog.Action.SHARE_VIEW, request=request._request, target=link)
        report = link.report
        insights = ensure_insights(report, "en")
        profile = report.profile
        return Response(
            {
                "report": s.LabReportDetailSerializer(report).data,
                "profile": {
                    "display_name": profile.display_name,
                    "sex": profile.sex,
                    "birth_year": profile.birth_year,
                },
                "insights": insights,
                "expires_at": link.expires_at,
                "disclaimer": DISCLAIMER,
            }
        )


class BiomarkerListView(generics.ListAPIView[Biomarker]):
    serializer_class = s.BiomarkerSerializer
    pagination_class = None
    queryset = Biomarker.objects.prefetch_related("ranges", "conversions")


class ReferenceRangeUpdateView(generics.UpdateAPIView[ReferenceRange]):
    """Administrators curate the reference-range dataset."""

    permission_classes = [ReadOnlyOrAdminRole]
    serializer_class = s.ReferenceRangeSerializer
    queryset = ReferenceRange.objects.all()
    http_method_names = ["patch"]


class MetaView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(
            {
                "languages": SUPPORTED_LANGUAGES,
                "disclaimer": DISCLAIMER,
                "disclaimers": DISCLAIMERS_BY_LANGUAGE,
            }
        )
