import pytest

from apps.medical.models import Biomarker
from apps.medical.normalize import (
    BiomarkerIndex,
    classify,
    convert_to_canonical,
    is_critical,
    reference_range_for,
)
from apps.medical.units import normalize_unit

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("mg/dl", "mg/dL"),
        ("mg%", "mg/dL"),
        ("gm/dL", "g/dL"),
        ("umol/L", "µmol/L"),
        ("μmol/l", "µmol/L"),
        ("x10^3/uL", "10^3/µL"),
        ("K/uL", "10^3/µL"),
        ("10^9/L", "10^9/L"),
        ("IU/L", "U/L"),
        ("uIU/mL", "mIU/L"),
        ("mEq/L", "mEq/L"),
        ("cells/cumm", "/µL"),
        ("lakhs/cumm", "lakh/µL"),
        ("103/uL", "10^3/µL"),
        ("", ""),
        (None, ""),
        ("weird", "weird"),
    ],
)
def test_normalize_unit(raw, expected):
    assert normalize_unit(raw) == expected


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        ("Hb", "hemoglobin"),
        ("HAEMOGLOBIN", "hemoglobin"),
        ("S. Creatinine", "creatinine"),
        ("SGPT", "alt"),
        ("ALT (SGPT)", "alt"),
        ("Serum Ferritin", "ferritin"),
        ("FBS", "glucose_fasting"),
        ("Total Leucocyte Count", "wbc"),
        ("Hemoglobin A1c", "hba1c"),
        ("Hemoglobn", "hemoglobin"),  # fuzzy typo
        ("Thyroid Stimulating Hormone (TSH)", "tsh"),
        ("Vitamin D (25-OH)", "vitamin_d"),
    ],
)
def test_resolve_aliases(raw, code):
    biomarker = BiomarkerIndex.load().resolve(raw)
    assert biomarker is not None and biomarker.code == code


def test_resolve_unknown():
    index = BiomarkerIndex.load()
    assert index.resolve("Unobtainium") is None
    assert index.resolve("   ") is None


@pytest.mark.parametrize(
    ("code", "value", "unit", "expected"),
    [
        ("glucose_fasting", 5.5, "mmol/L", 99.09),
        ("total_cholesterol", 5.0, "mmol/l", 193.35),
        ("creatinine", 88.4, "umol/L", 1.0),
        ("hba1c", 48, "mmol/mol", 6.54),
        ("hemoglobin", 120, "g/L", 12.0),
        ("hemoglobin", 13.0, "g/dL", 13.0),
        ("vitamin_d", 50, "nmol/L", 20.03),
    ],
)
def test_conversions(code, value, unit, expected):
    biomarker = Biomarker.objects.get(code=code)
    assert convert_to_canonical(biomarker, value, unit) == pytest.approx(expected, rel=2e-3)


def test_unknown_unit_returns_none():
    assert convert_to_canonical(Biomarker.objects.get(code="hemoglobin"), 1, "furlongs") is None


def test_reference_ranges_by_sex():
    hb = Biomarker.objects.get(code="hemoglobin")
    assert reference_range_for(hb, "male") == (13.5, 17.5)
    assert reference_range_for(hb, "female") == (12.0, 15.5)
    assert reference_range_for(hb, "unspecified") == (12.0, 17.5)  # union of both
    glucose = Biomarker.objects.get(code="glucose_fasting")
    assert reference_range_for(glucose, "male") == (70.0, 99.0)
    hdl = Biomarker.objects.get(code="hdl")
    assert reference_range_for(hdl, "unspecified") == (40.0, None)


def test_classify_and_critical():
    assert classify(5, 10, 20) == "low"
    assert classify(25, 10, 20) == "high"
    assert classify(15, 10, 20) == "normal"
    assert classify(15, None, None) == "unknown"
    assert classify(250, None, 199) == "high"
    potassium = Biomarker.objects.get(code="potassium")
    assert is_critical(potassium, 6.5)
    assert is_critical(potassium, 2.5)
    assert not is_critical(potassium, 4.0)
    assert not is_critical(None, 100)
