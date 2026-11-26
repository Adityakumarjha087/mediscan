import datetime

import pytest

from apps.ai.parsing import (
    find_lab_name,
    find_report_date,
    parse_date,
    parse_lab_text,
    parse_line,
    parse_range,
)


@pytest.mark.parametrize(
    ("line", "name", "value", "unit", "low", "high", "flag"),
    [
        ("Hemoglobin 11.2 L g/dL 12.0 - 15.5", "Hemoglobin", 11.2, "g/dL", 12.0, 15.5, "low"),
        ("Fasting Glucose: 108 mg/dL 70-99 H", "Fasting Glucose", 108, "mg/dL", 70, 99, "high"),
        ("LDL Cholesterol 142 H mg/dL < 100", "LDL Cholesterol", 142, "mg/dL", None, 100, "high"),
        ("HDL Cholesterol 44 mg/dL > 40", "HDL Cholesterol", 44, "mg/dL", 40, None, ""),
        ("Vitamin D (25-OH) 18 ng/mL 30 to 100", "Vitamin D (25-OH)", 18, "ng/mL", 30, 100, ""),
        ("Platelet Count 1,250 10^3/uL 150 - 450", "Platelet Count", 1250, "10^3/uL", 150, 450, ""),
        ("K 4.1 mmol/L 3.5 - 5.1", "K", 4.1, "mmol/L", 3.5, 5.1, ""),
        ("TSH <0.01 mIU/L", "TSH", 0.01, "mIU/L", None, None, ""),
    ],
)
def test_parse_line_variants(line, name, value, unit, low, high, flag):
    parsed = parse_line(line)
    assert parsed is not None
    assert parsed.name == name
    assert parsed.value == pytest.approx(value)
    assert parsed.unit == unit
    assert parsed.ref_low == low
    assert parsed.ref_high == high
    assert parsed.flag_hint == flag


@pytest.mark.parametrize(
    "line",
    [
        "Patient: Demo Person Age: 45",
        "Page 1 of 2",
        "Test Result Unit Reference Range",
        "12345",
        "Date: 2026-01-01",
        "Hello",
    ],
)
def test_parse_line_skips_noise(line):
    assert parse_line(line) is None


def test_parse_range_forms():
    assert parse_range("13.5 – 17.5")[:2] == (13.5, 17.5)
    assert parse_range("Up to 40")[:2] == (None, 40.0)
    assert parse_range("above 60")[:2] == (60.0, None)
    assert parse_range("n/a")[:2] == (None, None)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2026-03-14", datetime.date(2026, 3, 14)),
        ("14/03/2026", datetime.date(2026, 3, 14)),
        ("03/25/2026", datetime.date(2026, 3, 25)),
        ("14 Mar 2026", datetime.date(2026, 3, 14)),
        ("March 14, 2026", datetime.date(2026, 3, 14)),
        ("31/02/2026", None),
        ("no date", None),
        ("14 Foo 2026", None),
    ],
)
def test_parse_date(text, expected):
    assert parse_date(text) == expected


def test_report_date_prefers_collection_date():
    text = "Reported: 2026-04-02\nCollected: 2026-04-01"
    assert find_report_date(text) == datetime.date(2026, 4, 1)


def test_lab_name_and_full_text():
    text = (
        "City Pathology Laboratory\nPatient: Demo\nCollected: 01 Feb 2026\n"
        "Hb 11.0 g/dL 12-15.5\nHb 11.0 g/dL 12-15.5\nGlucose 90 mg/dL 70 - 99\n"
    )
    result = parse_lab_text(text)
    assert result.lab_name == "City Pathology Laboratory"
    assert result.report_date == datetime.date(2026, 2, 1)
    assert [t.name for t in result.tests] == ["Hb", "Glucose"]  # de-duplicated
    assert find_lab_name([]) == ""
