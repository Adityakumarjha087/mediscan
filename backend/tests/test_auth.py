import re

import pytest
from allauth.account.models import EmailAddress
from django.core import mail
from django.test import Client

from apps.accounts.models import User
from apps.core.models import AuditLog
from tests.conftest import PASSWORD, make_user

pytestmark = pytest.mark.django_db


def test_register_verify_login_refresh_logout(anon):
    resp = anon.post(
        "/api/auth/register/",
        {"email": "New@Example.com", "password": PASSWORD, "first_name": "Nia"},
        format="json",
    )
    assert resp.status_code == 201, resp.data
    user = User.objects.get(email="new@example.com")
    assert user.profiles.get().relationship == "self"  # default self profile
    assert len(mail.outbox) == 1
    key = re.search(r"/verify-email/(\S+)", mail.outbox[0].body).group(1)

    blocked = anon.post(
        "/api/auth/login/", {"email": "new@example.com", "password": PASSWORD}, format="json"
    )
    assert blocked.status_code == 403
    assert blocked.data["error"]["code"] == "email_not_verified"

    assert anon.post("/api/auth/verify-email/", {"key": "bogus"}, format="json").status_code == 400
    assert anon.post("/api/auth/verify-email/", {"key": key}, format="json").status_code == 200
    assert EmailAddress.objects.get(user=user).verified

    login = anon.post(
        "/api/auth/login/", {"email": "NEW@example.com", "password": PASSWORD}, format="json"
    )
    assert login.status_code == 200
    assert login.data["user"]["email_verified"] is True
    assert "mediscan_refresh" in login.cookies
    assert login.cookies["mediscan_refresh"]["httponly"]

    anon.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
    me = anon.get("/api/auth/me/")
    assert me.status_code == 200 and me.data["email"] == "new@example.com"
    assert (
        anon.patch("/api/auth/me/", {"preferred_language": "hi"}, format="json").data[
            "preferred_language"
        ]
        == "hi"
    )
    assert (
        anon.patch("/api/auth/me/", {"preferred_language": "xx"}, format="json").status_code == 400
    )

    old_refresh = login.data["refresh"]
    refreshed = anon.post("/api/auth/refresh/", {}, format="json")  # uses cookie
    assert refreshed.status_code == 200 and refreshed.data["access"]
    reuse = anon.post("/api/auth/refresh/", {"refresh": old_refresh}, format="json")
    assert reuse.status_code == 401  # rotated + blacklisted

    assert anon.post("/api/auth/logout/", {}, format="json").status_code == 204
    after = Client().post("/api/auth/refresh/", content_type="application/json")
    assert after.status_code == 401
    actions = set(AuditLog.objects.values_list("action", flat=True))
    assert {"auth.register", "auth.email_verified", "auth.login"} <= actions


def test_register_validation(anon, user):
    dup = anon.post(
        "/api/auth/register/", {"email": user.email, "password": PASSWORD}, format="json"
    )
    assert dup.status_code == 400
    assert dup.data["error"]["code"] == "invalid"
    assert "email" in dup.data["error"]["fields"]
    weak = anon.post(
        "/api/auth/register/", {"email": "w@example.com", "password": "password1"}, format="json"
    )
    assert weak.status_code == 400


def test_login_failure_is_audited(anon, user):
    resp = anon.post("/api/auth/login/", {"email": user.email, "password": "wrong"}, format="json")
    assert resp.status_code == 401
    log = AuditLog.objects.get(action="auth.login_failed")
    assert user.email not in str(log.metadata)  # only a hash is stored


def test_resend_does_not_leak_accounts(anon):
    make_user("pending@example.com", verified=False)
    for email in ("pending@example.com", "nobody@example.com"):
        resp = anon.post("/api/auth/resend-verification/", {"email": email}, format="json")
        assert resp.status_code == 200
    assert len(mail.outbox) == 1


def test_refresh_requires_token(anon):
    assert anon.post("/api/auth/refresh/", {}, format="json").status_code == 401
    assert anon.post("/api/auth/refresh/", {"refresh": "garbage"}, format="json").status_code == 401
    assert anon.post("/api/auth/logout/", {"refresh": "garbage"}, format="json").status_code == 204


def test_providers_endpoint(anon, settings):
    assert anon.get("/api/auth/providers/").data["google"] is False
    settings.GOOGLE_CLIENT_ID, settings.GOOGLE_CLIENT_SECRET = "id", "secret"
    data = anon.get("/api/auth/providers/").data
    assert data["google"] is True and data["google_login_url"] == "/accounts/google/login/"


def test_social_complete_swaps_session_for_jwt(user):
    client = Client()
    client.force_login(user)
    resp = client.get("/api/auth/social/complete/")
    assert resp.status_code == 302
    assert "/auth/callback#access=" in resp["Location"]
    assert "mediscan_refresh" in resp.cookies
    assert Client().get("/api/auth/social/complete/")["Location"].endswith("/login?error=social")


def test_protected_endpoints_require_auth(anon):
    resp = anon.get("/api/reports/")
    assert resp.status_code == 401
    assert resp.data["error"]["code"] == "not_authenticated"
