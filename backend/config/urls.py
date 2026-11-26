from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from apps.accounts.views import AccountView
from apps.core.views import AuditLogListView, HealthView
from apps.profiles.views import FamilyProfileViewSet
from apps.reports.views import (
    BiomarkerListView,
    LabReportViewSet,
    MetaView,
    PublicShareView,
    ReferenceRangeUpdateView,
    ShareRevokeView,
)

router = DefaultRouter()
router.register("profiles", FamilyProfileViewSet, basename="profile")
router.register("reports", LabReportViewSet, basename="report")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("allauth.urls")),  # Google OAuth flow (allauth)
    path("api/health/", HealthView.as_view(), name="health"),
    path("api/meta/", MetaView.as_view(), name="meta"),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/account/", AccountView.as_view(), name="account"),
    path("api/shares/<int:pk>/", ShareRevokeView.as_view(), name="share-revoke"),
    path("api/public/shares/<str:token>/", PublicShareView.as_view(), name="public-share"),
    path("api/biomarkers/", BiomarkerListView.as_view(), name="biomarkers"),
    path(
        "api/reference-ranges/<int:pk>/", ReferenceRangeUpdateView.as_view(), name="reference-range"
    ),
    path("api/admin/audit-logs/", AuditLogListView.as_view(), name="audit-logs"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    path("api/", include(router.urls)),
]
