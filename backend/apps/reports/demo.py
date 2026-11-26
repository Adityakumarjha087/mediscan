"""Demo-data seeding (synthetic only)."""

from __future__ import annotations

import hashlib
from typing import Any

from allauth.account.models import EmailAddress
from django.db import transaction

from apps.accounts.models import User
from apps.medical.loader import sync_reference_data
from apps.medical.models import Biomarker
from apps.profiles.models import FamilyProfile
from apps.reports.models import LabReport
from apps.reports.services.insights import ensure_insights
from apps.reports.services.pipeline import process_report
from apps.reports.storage import save_blob
from apps.reports.synthetic import DEMO_SCENARIOS, Row, demo_report, render_pdf

DEMO_EMAIL = "demo@mediscan.dev"
DEMO_PASSWORD = "MediScan-Demo-2026!"
ADMIN_EMAIL = "admin@mediscan.dev"
ADMIN_PASSWORD = "MediScan-Admin-2026!"


def _verified_user(email: str, password: str, **extra: Any) -> User:
    user = User.objects.filter(email=email).first()
    if user is None:
        user = User.objects.create_user(email=email, password=password, **extra)
    else:
        user.set_password(password)
        for key, value in extra.items():
            setattr(user, key, value)
        user.save()
    EmailAddress.objects.update_or_create(
        user=user, email=email, defaults={"verified": True, "primary": True}
    )
    return user


def seed_demo(languages: tuple[str, ...] = ("en",)) -> dict[str, int]:
    if not Biomarker.objects.exists():
        sync_reference_data()
    with transaction.atomic():
        user = _verified_user(DEMO_EMAIL, DEMO_PASSWORD, first_name="Demo")
        _verified_user(
            ADMIN_EMAIL,
            ADMIN_PASSWORD,
            first_name="Admin",
            role=User.Role.ADMIN,
            is_staff=True,
            is_superuser=True,
        )
        for report in LabReport.objects.filter(profile__owner=user):
            report.delete()
        user.profiles.all().delete()
    reports = 0
    for scenario in DEMO_SCENARIOS:
        meta: dict[str, Any] = scenario["profile"]  # type: ignore[assignment]
        profile = FamilyProfile.objects.create(owner=user, **meta)
        for date, rows in scenario["reports"]:  # type: ignore[attr-defined]
            pdf = render_pdf(demo_report(list[Row](rows), date, meta["display_name"], meta["sex"]))
            report = LabReport.objects.create(
                profile=profile,
                uploaded_by=user,
                original_filename=f"lab-{date}.pdf",
                content_type="application/pdf",
                file_path=save_blob(pdf),
                file_sha256=hashlib.sha256(pdf).hexdigest(),
            )
            process_report(report)
            for language in languages:
                ensure_insights(report, language)
            reports += 1
    return {"profiles": len(DEMO_SCENARIOS), "reports": reports}
