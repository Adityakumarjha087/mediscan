import datetime

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.utils import timezone

from apps.accounts.models import User
from apps.core.models import AuditLog
from apps.reports.models import LabReport, ShareLink, TestResult
from tests.conftest import PASSWORD

pytestmark = pytest.mark.django_db


@pytest.fixture
def report(api, profile, pdf_bytes, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        resp = api.post(
            "/api/reports/",
            {"file": SimpleUploadedFile("r.pdf", pdf_bytes), "profile": profile.pk},
            format="multipart",
        )
    return LabReport.objects.get(pk=resp.data["id"])


def test_share_link_lifecycle(api, anon, report, settings):
    created = api.post(
        f"/api/reports/{report.pk}/shares/",
        {"expires_in_hours": 24, "label": "Dr. Rao"},
        format="json",
    )
    assert created.status_code == 201
    token = created.data["token"]
    assert created.data["path"] == f"/share/{token}"
    link = ShareLink.objects.get()
    assert link.token_hash != token and link.token_hash == ShareLink.hash_token(token)

    public = anon.get(f"/api/public/shares/{token}/")
    assert public.status_code == 200
    assert public.data["disclaimer"] and public.data["profile"]["display_name"] == "Alice"
    assert len(public.data["report"]["results"]) == 5
    assert public.data["insights"]["questions"]
    link.refresh_from_db()
    assert link.view_count == 1 and link.last_viewed_at is not None
    assert anon.post(f"/api/public/shares/{token}/").status_code in (401, 403, 405)

    listing = api.get(f"/api/reports/{report.pk}/shares/").data
    assert listing[0]["is_active"] and "token" not in listing[0]

    assert api.delete(f"/api/shares/{link.pk}/").status_code == 204
    assert api.delete(f"/api/shares/{link.pk}/").status_code == 204  # idempotent
    assert anon.get(f"/api/public/shares/{token}/").status_code == 404
    actions = list(AuditLog.objects.values_list("action", flat=True))
    assert {"share.create", "share.view", "share.revoke"} <= set(actions)


def test_share_expiry_and_validation(api, anon, report, other_user):
    too_long = api.post(
        f"/api/reports/{report.pk}/shares/", {"expires_in_hours": 1000}, format="json"
    )
    assert too_long.status_code == 400
    created = api.post(f"/api/reports/{report.pk}/shares/", {}, format="json")
    token = created.data["token"]
    ShareLink.objects.update(expires_at=timezone.now() - datetime.timedelta(minutes=1))
    assert anon.get(f"/api/public/shares/{token}/").status_code == 404
    assert anon.get("/api/public/shares/not-a-token/").status_code == 404
    from tests.conftest import auth_client

    other = auth_client(other_user)
    assert other.delete(f"/api/shares/{ShareLink.objects.get().pk}/").status_code == 404


def test_health_values_are_encrypted_at_rest(report):
    result = report.results.first()
    with connection.cursor() as cursor:
        cursor.execute("SELECT value, raw_name FROM reports_testresult WHERE id = %s", [result.pk])
        raw_value, raw_name = cursor.fetchone()
        cursor.execute(
            "SELECT display_name FROM profiles_familyprofile WHERE id = %s", [report.profile_id]
        )
        (raw_profile_name,) = cursor.fetchone()
    assert raw_value.startswith("gAAAA") and result.value not in raw_value
    assert raw_name.startswith("gAAAA")
    assert raw_profile_name.startswith("gAAAA") and "Alice" not in raw_profile_name
    assert TestResult.objects.get(pk=result.pk).value == result.value


def test_key_rotation(settings):
    from cryptography.fernet import Fernet

    from apps.core.encryption import decrypt_str, encrypt_str, reset_cipher_cache

    old, new = Fernet.generate_key().decode(), Fernet.generate_key().decode()
    settings.FIELD_ENCRYPTION_KEY = old
    reset_cipher_cache()
    token = encrypt_str("ferritin 9")
    settings.FIELD_ENCRYPTION_KEY = f"{new},{old}"
    reset_cipher_cache()
    assert decrypt_str(token) == "ferritin 9"
    settings.FIELD_ENCRYPTION_KEY = ""
    reset_cipher_cache()


def test_account_export_json(api, report):
    resp = api.get("/api/account/")
    assert resp.status_code == 200
    assert "attachment" in resp["Content-Disposition"]
    data = resp.data
    assert data["account"]["email"] == "alice@example.com"
    exported = data["profiles"][0]["reports"][0]
    assert exported["results"][0]["value"] == "11.2"
    assert exported["results"][0]["explanations"]["en"]["citations"]
    assert exported["doctor_questions"]["en"]
    assert AuditLog.objects.filter(action="account.export").exists()


def test_account_deletion_erases_everything(api, user, report, settings):
    user_id = user.pk
    blob = settings.MEDIA_ROOT / "reports" / report.file_path
    assert blob.exists()
    assert (
        api.delete(
            "/api/account/", {"confirm": "nope", "password": PASSWORD}, format="json"
        ).status_code
        == 400
    )
    assert (
        api.delete(
            "/api/account/", {"confirm": "DELETE", "password": "wrong"}, format="json"
        ).status_code
        == 400
    )
    resp = api.delete("/api/account/", {"confirm": "DELETE", "password": PASSWORD}, format="json")
    assert resp.status_code == 204
    assert not User.objects.filter(pk=user.pk).exists()
    assert not LabReport.objects.exists() and not TestResult.objects.exists()
    assert not blob.exists()
    log = AuditLog.objects.get(action="account.delete")
    assert log.actor is None and log.metadata["deleted_reports"] == 1
    assert not AuditLog.objects.filter(actor_label=f"user:{user_id}").exists()
    assert AuditLog.objects.filter(actor_label="deleted-user", action="report.upload").exists()


def test_social_only_account_can_delete_without_password(user):
    from tests.conftest import auth_client

    user.set_unusable_password()
    user.save()
    resp = auth_client(user).delete("/api/account/", {"confirm": "DELETE"}, format="json")
    assert resp.status_code == 204
