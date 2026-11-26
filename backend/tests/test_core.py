import pytest
from django.core.management import call_command

from apps.ai.embeddings import HashingEmbedder
from apps.core.models import AuditLog, audit
from apps.medical.models import Biomarker, ReferenceRange
from apps.medical.rag import retrieve
from apps.reports.models import LabReport
from apps.reports.tasks import generate_insights_task, process_report_task
from tests.conftest import auth_client

pytestmark = pytest.mark.django_db


def test_health(anon):
    resp = anon.get("/api/health/")
    assert resp.status_code == 200
    assert resp.data["status"] == "ok"
    assert resp.data["checks"] == {"database": "ok", "cache": "ok"}
    assert resp.data["llm_provider"] == "fake"
    assert "X-Request-ID" in resp


def test_request_id_propagates(anon):
    resp = anon.get("/api/meta/", HTTP_X_REQUEST_ID="abc123")
    assert resp["X-Request-ID"] == "abc123"
    assert set(resp.data["languages"]) == {"en", "hi", "es"}


def test_error_envelope(api):
    resp = api.get("/api/reports/00000000-0000-0000-0000-000000000000/")
    assert resp.status_code == 404
    assert resp.data["error"]["code"] == "not_found"
    assert resp.data["error"]["request_id"]


def test_unhandled_errors_return_json_500(api, monkeypatch):
    from apps.profiles import views

    def boom(*args, **kwargs):
        raise RuntimeError("kaboom")

    monkeypatch.setattr(views.FamilyProfileViewSet, "list", boom)
    api.raise_request_exception = False
    resp = api.get("/api/profiles/")
    assert resp.status_code == 500
    assert resp.json()["error"]["code"] == "server_error"


def test_rate_limit_on_login(anon, settings):
    rates = dict(settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"])
    from rest_framework.throttling import ScopedRateThrottle

    original = ScopedRateThrottle.THROTTLE_RATES
    ScopedRateThrottle.THROTTLE_RATES = {**rates, "auth": "3/min"}
    try:
        codes = [
            anon.post(
                "/api/auth/login/", {"email": "a@b.co", "password": "x"}, format="json"
            ).status_code
            for _ in range(5)
        ]
    finally:
        ScopedRateThrottle.THROTTLE_RATES = original
    assert codes[:3] == [401, 401, 401] and codes[-1] == 429


def test_audit_log_admin_only(api, admin_user):
    audit("auth.login", actor=admin_user, target=admin_user)
    assert api.get("/api/admin/audit-logs/").status_code == 403
    admin = auth_client(admin_user)
    resp = admin.get("/api/admin/audit-logs/?action=auth.login")
    assert resp.status_code == 200 and resp.data["count"] == 1
    assert str(AuditLog.objects.get()).endswith(f"user:{admin_user.pk}")


def test_reference_data_read_and_admin_curation(api, admin_user):
    biomarkers = api.get("/api/biomarkers/").data
    assert len(biomarkers) == 25
    hb = next(b for b in biomarkers if b["code"] == "hemoglobin")
    assert {r["sex"] for r in hb["ranges"]} == {"male", "female"}
    assert {"from_unit": "g/L", "factor": 0.1, "offset": 0.0} in hb["conversions"]
    rng = ReferenceRange.objects.get(biomarker__code="glucose_fasting")
    assert (
        api.patch(f"/api/reference-ranges/{rng.pk}/", {"high": 100}, format="json").status_code
        == 403
    )
    admin = auth_client(admin_user)
    assert (
        admin.patch(f"/api/reference-ranges/{rng.pk}/", {"low": 200}, format="json").status_code
        == 400
    )
    assert (
        admin.patch(f"/api/reference-ranges/{rng.pk}/", {"high": 100}, format="json").data["high"]
        == 100
    )


def test_openapi_schema(anon):
    resp = anon.get("/api/schema/")
    assert resp.status_code == 200
    assert b"/api/reports/" in resp.content
    assert anon.get("/api/docs/").status_code == 200


def test_hashing_embedder_properties():
    emb = HashingEmbedder(64)
    a, b = emb.embed(["low hemoglobin anemia", "low hemoglobin anemia"])
    assert a == b and abs(sum(x * x for x in a) - 1.0) < 1e-9
    assert emb.embed_one("") == [0.0] * 64


def test_rag_retrieval_prefers_flag_specific_chunks():
    hb = Biomarker.objects.get(code="hemoglobin")
    chunks = retrieve("hemoglobin low result meaning", biomarker=hb, flag="low", k=3)
    assert chunks[0].kind in ("about", "low")
    assert {c.kind for c in chunks[:2]} == {"about", "low"}
    assert chunks[-1].kind == "general"
    general = retrieve("why can lab results vary", k=2)
    assert all(c.kind == "general" for c in general)
    assert general[0].title == "Why lab results can vary"
    assert general[0].citation(1)["index"] == 1


def test_tasks_handle_missing_reports():
    assert process_report_task("00000000-0000-0000-0000-000000000000") == "missing"
    assert generate_insights_task("00000000-0000-0000-0000-000000000000", "en") == "missing"


def test_generate_insights_task(profile, pdf_bytes):
    import hashlib

    from apps.reports.storage import save_blob

    report = LabReport.objects.create(
        profile=profile,
        content_type="application/pdf",
        file_path=save_blob(pdf_bytes),
        file_sha256=hashlib.sha256(pdf_bytes).hexdigest(),
    )
    assert process_report_task(str(report.pk)) == "completed"
    assert generate_insights_task(str(report.pk), "hi") == "ok"
    assert report.insights.filter(language="hi").exists()


def test_management_commands(tmp_path, capsys):
    call_command("load_reference_data")
    call_command("generate_samples", out=str(tmp_path))
    assert len(list(tmp_path.glob("*.pdf"))) == 6 and len(list(tmp_path.glob("*.png"))) == 6
    call_command("evaluate_extraction", reports=3, mode="pdf")
    call_command("seed_demo", languages="en")
    out = capsys.readouterr().out
    assert "recall_pct" in out and "demo@mediscan.dev" in out
    assert LabReport.objects.filter(status="completed").count() == 6
    call_command("seed_demo")  # idempotent
    assert LabReport.objects.count() == 6
