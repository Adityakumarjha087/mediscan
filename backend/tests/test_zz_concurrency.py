"""Runs last: transactional tests flush the DB (incl. reference data) on teardown."""

import threading

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection

from apps.reports.models import LabReport
from tests.conftest import auth_client, make_pdf, make_user


@pytest.mark.django_db(transaction=True)
def test_concurrent_identical_uploads_create_one_report(settings):
    from apps.medical.loader import sync_reference_data
    from apps.profiles.models import FamilyProfile

    sync_reference_data()
    settings.CELERY_TASK_ALWAYS_EAGER = True
    user = make_user("race@example.com")
    profile = FamilyProfile.objects.create(owner=user, display_name="Race")
    data = make_pdf()
    barrier = threading.Barrier(4)
    codes: list[int] = []

    def worker():
        client = auth_client(user)
        barrier.wait()
        resp = client.post(
            "/api/reports/",
            {"file": SimpleUploadedFile("r.pdf", data), "profile": profile.pk},
            format="multipart",
        )
        codes.append(resp.status_code)
        connection.close()

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(codes) == [202, 409, 409, 409]
    assert LabReport.objects.filter(profile=profile).count() == 1
    report = LabReport.objects.get(profile=profile)
    assert report.status == "completed"
    blobs = list((settings.MEDIA_ROOT / "reports").iterdir())
    assert len(blobs) == 1  # losers' blobs were cleaned up
