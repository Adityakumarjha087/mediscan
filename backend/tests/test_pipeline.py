import datetime
import hashlib

import pytest

from apps.ai.types import ExtractionError
from apps.reports.benchmark import run_benchmark
from apps.reports.models import LabReport
from apps.reports.services import ingest as ingest_module
from apps.reports.services.ingest import ingest, ocr_available, sniff_content_type
from apps.reports.services.pipeline import process_report
from apps.reports.storage import load_blob, save_blob
from apps.reports.synthetic import Row, render_png
from tests.conftest import make_pdf

pytestmark = pytest.mark.django_db


def _report(profile, data: bytes, content_type: str = "application/pdf") -> LabReport:
    return LabReport.objects.create(
        profile=profile,
        uploaded_by=profile.owner,
        original_filename="x.pdf",
        content_type=content_type,
        file_path=save_blob(data),
        file_sha256=hashlib.sha256(data).hexdigest(),
    )


def test_process_pdf_extracts_normalises_and_flags(profile, pdf_bytes):
    report = process_report(_report(profile, pdf_bytes))
    assert report.status == LabReport.Status.COMPLETED, report.error
    assert report.report_date == datetime.date(2026, 3, 14)
    assert report.lab_name == "Synthetic Diagnostics Laboratory"
    assert report.extraction_method == "pdf-text+rule-based"
    results = {r.biomarker.code: r for r in report.results.select_related("biomarker")}
    assert set(results) == {"hemoglobin", "glucose_fasting", "ldl", "vitamin_d", "tsh"}
    hb = results["hemoglobin"]
    assert (hb.flag, hb.range_source, hb.ref_low, hb.ref_high) == ("low", "report", 12.0, 15.5)
    glucose = results["glucose_fasting"]  # 6.4 mmol/L -> mg/dL
    assert glucose.unit == "mmol/L" and glucose.canonical_unit == "mg/dL"
    assert float(glucose.value_canonical) == pytest.approx(115.3, rel=1e-3)
    assert glucose.ref_low == pytest.approx(70.26, rel=1e-3)
    assert glucose.flag == "high"
    assert results["ldl"].flag == "normal"
    vit_d = results["vitamin_d"]  # no printed range -> curated DB range, converted nmol/L
    assert vit_d.range_source == "reference_db"
    assert float(vit_d.value_canonical) == pytest.approx(20.83, rel=1e-3)
    assert vit_d.flag == "low"
    assert report.raw_text == ""  # data minimisation


def test_unknown_test_with_range_is_kept_and_noise_dropped(profile):
    pdf = make_pdf(
        [
            Row("Hemoglobin", "14", "g/dL", "12 - 15.5"),
            Row("Zinc Protoporphyrin", "90", "ug/dL", "0 - 60"),
            Row("Mystery Line", "3", "", ""),
        ]
    )
    report = process_report(_report(profile, pdf))
    names = {r.display_name: r for r in report.results.all()}
    assert set(names) == {"Hemoglobin", "Zinc Protoporphyrin"}
    assert names["Zinc Protoporphyrin"].flag == "high"
    assert names["Zinc Protoporphyrin"].biomarker is None


def test_unknown_unit_falls_back_to_printed_range(profile):
    pdf = make_pdf([Row("Hemoglobin", "8", "weird/unit", "10 - 20")])
    result = process_report(_report(profile, pdf)).results.get()
    assert result.canonical_unit == "" and result.flag == "low"


def test_critical_value_flagged(profile):
    pdf = make_pdf([Row("Potassium", "6.8", "mmol/L", "3.5 - 5.1", "H")])
    result = process_report(_report(profile, pdf)).results.get()
    assert result.flag == "high" and result.is_critical


def test_corrupt_pdf_fails_gracefully(profile):
    report = process_report(_report(profile, b"%PDF-1.4 garbage"))
    assert report.status == LabReport.Status.FAILED
    assert "could not be opened" in report.error


def test_pdf_without_recognisable_values_fails(profile):
    pdf = make_pdf([Row("Comment", "see", "notes", "")])
    report = process_report(_report(profile, pdf))
    assert report.status == LabReport.Status.FAILED
    assert "No lab values" in report.error


def test_image_without_ocr_fails_with_clear_message(profile, pdf_bytes, monkeypatch):
    monkeypatch.setattr(ingest_module, "ocr_available", lambda: False)
    report = process_report(_report(profile, render_png(pdf_bytes), "image/png"))
    assert report.status == LabReport.Status.FAILED
    assert "OCR" in report.error


def test_image_ocr_path_uses_ocr_text(profile, pdf_bytes, monkeypatch):
    """OCR is mocked so this runs without tesseract on the host."""
    text = "Hemoglobin 10.1 g/dL 12.0 - 15.5\nCollected: 2026-02-01"
    monkeypatch.setattr(ingest_module, "ocr_available", lambda: True)
    monkeypatch.setattr(ingest_module, "_ocr_image", lambda image: text)
    report = process_report(_report(profile, render_png(pdf_bytes), "image/png"))
    assert report.status == LabReport.Status.COMPLETED
    assert report.extraction_method.startswith("image-ocr")
    assert report.results.get().flag == "low"


def test_scanned_pdf_is_rasterised(monkeypatch, pdf_bytes):
    import pymupdf

    scanned = pymupdf.open()
    page = scanned.new_page()
    page.insert_image(page.rect, stream=render_png(pdf_bytes))
    monkeypatch.setattr(ingest_module, "ocr_available", lambda: False)
    document = ingest(scanned.tobytes(), "application/pdf")
    assert document.method == "pdf-scan-vision" and len(document.images) == 1


@pytest.mark.ocr
@pytest.mark.skipif(not ocr_available(), reason="tesseract binary not installed on this host")
def test_real_tesseract_ocr(profile, pdf_bytes):
    report = process_report(_report(profile, render_png(pdf_bytes, dpi=200), "image/png"))
    assert report.status == LabReport.Status.COMPLETED
    assert report.results.filter(biomarker__code="hemoglobin").exists()


def test_sniff_and_unsupported_types():
    assert sniff_content_type(b"%PDF-1.7") == "application/pdf"
    assert sniff_content_type(b"\x89PNG\r\n\x1a\nxxxx") == "image/png"
    assert sniff_content_type(b"\xff\xd8\xff\xe0") == "image/jpeg"
    assert sniff_content_type(b"GIF89a") is None
    with pytest.raises(ExtractionError):
        ingest(b"x", "text/plain")
    with pytest.raises(ExtractionError):
        ingest(b"\x89PNG\r\n\x1a\nnot really", "image/png")


def test_blob_storage_roundtrip_is_encrypted(settings):
    name = save_blob(b"%PDF-secret")
    raw = (settings.MEDIA_ROOT / "reports" / name).read_bytes()
    assert b"secret" not in raw
    assert load_blob(name) == b"%PDF-secret"


def test_benchmark_on_synthetic_reports():
    result = run_benchmark(n_reports=15, seed=3, mode="pdf")
    assert result["recall_pct"] >= 95
    assert result["flag_accuracy_pct"] >= 95
