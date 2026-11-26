from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

os.environ.setdefault("DJANGO_TESTING", "true")

import pytest
from allauth.account.models import EmailAddress
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.ai.providers import reset_provider_cache
from apps.profiles.models import FamilyProfile
from apps.reports.synthetic import Row, SyntheticReport, render_pdf

PASSWORD = "Sup3r-Secret-pass!"


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup: Any, django_db_blocker: Any) -> None:
    from apps.medical.loader import sync_reference_data

    with django_db_blocker.unblock():
        sync_reference_data()


@pytest.fixture(autouse=True)
def _test_settings(settings: Any, tmp_path: Path) -> Iterator[None]:
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.CELERY_TASK_ALWAYS_EAGER = True
    settings.LLM_PROVIDER = "fake"
    settings.OCR_ENABLED = True
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    from config.celery import app

    app.conf.task_always_eager = True
    app.conf.task_eager_propagates = True
    cache.clear()
    reset_provider_cache()
    yield
    reset_provider_cache()


def make_user(email: str = "alice@example.com", verified: bool = True, **extra: Any) -> User:
    user = User.objects.create_user(email=email, password=PASSWORD, **extra)
    EmailAddress.objects.create(user=user, email=email, verified=verified, primary=True)
    return user


@pytest.fixture
def user(db: Any) -> User:
    return make_user()


@pytest.fixture
def other_user(db: Any) -> User:
    return make_user("bob@example.com")


@pytest.fixture
def admin_user(db: Any) -> User:
    return make_user("root@example.com", role=User.Role.ADMIN)


@pytest.fixture
def profile(user: User) -> FamilyProfile:
    return FamilyProfile.objects.create(
        owner=user, display_name="Alice", relationship="self", sex="female", birth_year=1990
    )


def auth_client(user: User) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def api(user: User) -> APIClient:
    return auth_client(user)


@pytest.fixture
def anon() -> APIClient:
    return APIClient()


DEFAULT_ROWS = [
    Row("Hemoglobin", "11.2", "g/dL", "12.0 - 15.5", "L"),
    Row("Fasting Glucose", "6.4", "mmol/L", "3.9 - 5.5", "H"),
    Row("LDL Cholesterol", "95", "mg/dL", "< 100"),
    Row("Vitamin D", "52", "nmol/L", ""),
    Row("TSH", "2.0", "mIU/L", "0.4 - 4.0"),
]


def make_pdf(rows: list[Row] | None = None, date: str = "2026-03-14") -> bytes:
    import datetime

    return render_pdf(
        SyntheticReport(
            rows=rows or DEFAULT_ROWS, date=datetime.date.fromisoformat(date), sex="female"
        )
    )


@pytest.fixture
def pdf_bytes() -> bytes:
    return make_pdf()
