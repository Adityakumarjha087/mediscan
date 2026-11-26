"""Synthetic lab-report generator (demo data, tests and the extraction benchmark).

Every document produced here is clearly marked SYNTHETIC and contains no real patient data.
"""

from __future__ import annotations

import datetime
import io
import random
from dataclasses import dataclass, field

import pymupdf
from PIL import Image

from apps.medical.reference_data import BIOMARKERS, BiomarkerSpec


@dataclass
class Row:
    name: str
    value: str
    unit: str
    ref: str = ""
    flag: str = ""


@dataclass
class SyntheticReport:
    rows: list[Row]
    date: datetime.date
    lab: str = "Synthetic Diagnostics Laboratory"
    patient: str = "Demo Person"
    sex: str = "unspecified"
    truth: list[dict[str, object]] = field(default_factory=list)


def render_pdf(report: SyntheticReport) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 50.0

    def line(text: str, x: float = 50, size: float = 10, bold: bool = False) -> None:
        page.insert_text((x, y), text, fontsize=size, fontname="hebo" if bold else "helv")

    line(report.lab, size=15, bold=True)
    y += 18
    line("SYNTHETIC DEMO REPORT - NOT REAL PATIENT DATA", size=8)
    y += 22
    line(f"Patient: {report.patient}", size=10)
    line(f"Sex: {report.sex.title()}", x=330, size=10)
    y += 15
    line(f"Collected: {report.date.isoformat()}", size=10)
    line(f"Reported: {report.date.isoformat()}", x=330, size=10)
    y += 28
    for label, x in (("Test", 50), ("Result", 285), ("Unit", 355), ("Reference Range", 445)):
        line(label, x=x, size=10, bold=True)
    y += 6
    page.draw_line((50, y), (545, y))
    y += 16
    for row in report.rows:
        if y > 790:
            page = doc.new_page(width=595, height=842)
            y = 50.0
        line(row.name, size=10)
        line(f"{row.value} {row.flag}".strip(), x=285, size=10)
        line(row.unit.replace("µ", "u"), x=355, size=10)
        line(row.ref, x=445, size=10)
        y += 18
    y += 20
    line("End of report. Reference ranges are laboratory specific.", size=8)
    data: bytes = doc.tobytes()
    doc.close()
    return data


def render_png(pdf_bytes: bytes, dpi: int = 150) -> bytes:
    """Rasterise page 1 (simulates a photographed/scanned report without a text layer)."""
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
        pix = doc[0].get_pixmap(dpi=dpi)
        image = Image.open(io.BytesIO(pix.tobytes("png"))).convert("L")
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


def _fmt(value: float) -> str:
    if abs(value) >= 100:
        return f"{value:.0f}"
    if abs(value) >= 10:
        return f"{value:.1f}"
    return f"{value:.2f}"


def _range_for(spec: BiomarkerSpec, sex: str) -> tuple[float | None, float | None]:
    by_sex = {r.sex: r for r in spec.ranges}
    rng = by_sex.get(sex) or by_sex.get("any") or spec.ranges[0]
    return rng.low, rng.high


def random_report(rng: random.Random, n_tests: int = 10) -> SyntheticReport:
    """Random report with alias names, mixed units and ground truth for benchmarking."""
    sex = rng.choice(["male", "female"])
    specs = rng.sample(list(BIOMARKERS), k=min(n_tests, len(BIOMARKERS)))
    rows: list[Row] = []
    truth: list[dict[str, object]] = []
    for spec in specs:
        low, high = _range_for(spec, sex)
        lo = low if low is not None else (high or 1) * 0.4
        hi = high if high is not None else (low or 1) * 2.0
        canonical = rng.uniform(lo * 0.7, hi * 1.3)
        name = rng.choice((spec.name, *spec.aliases))
        name = rng.choice([name, name.upper(), name.title()])
        unit, factor, offset = spec.unit, 1.0, 0.0
        if spec.conversions and rng.random() < 0.35:
            conv = rng.choice(spec.conversions)
            unit, factor, offset = conv.unit, conv.factor, conv.offset
        printed = _fmt((canonical - offset) / factor)
        printed_canonical = float(printed) * factor + offset
        print_range = rng.random() < 0.7
        ref = ""
        exp_low, exp_high = low, high
        if print_range:
            p_low = None if low is None else float(_fmt((low - offset) / factor))
            p_high = None if high is None else float(_fmt((high - offset) / factor))
            if p_low is not None and p_high is not None:
                ref = f"{p_low:g} - {p_high:g}"
            elif p_high is not None:
                ref = f"< {p_high:g}"
            elif p_low is not None:
                ref = f"> {p_low:g}"
            exp_low = None if p_low is None else p_low * factor + offset
            exp_high = None if p_high is None else p_high * factor + offset
        if exp_low is not None and printed_canonical < exp_low:
            flag = "low"
        elif exp_high is not None and printed_canonical > exp_high:
            flag = "high"
        else:
            flag = "normal"
        rows.append(
            Row(
                name=name,
                value=printed,
                unit=unit,
                ref=ref,
                flag={"low": "L", "high": "H"}.get(flag, ""),
            )
        )
        truth.append({"code": spec.code, "value": round(printed_canonical, 3), "flag": flag})
    date = datetime.date(2026, 1, 1) + datetime.timedelta(days=rng.randint(0, 300))
    return SyntheticReport(rows=rows, date=date, sex=sex, truth=truth)


# ---- curated demo scenarios used by the seed command -----------------------------

DEMO_SCENARIOS: list[dict[str, object]] = [
    {
        "profile": {
            "display_name": "Alex (demo)",
            "relationship": "self",
            "sex": "male",
            "birth_year": 1986,
        },
        "reports": [
            (
                "2026-01-15",
                [
                    Row("Hemoglobin", "13.1", "g/dL", "13.5 - 17.5", "L"),
                    Row("WBC Count", "6.8", "10^3/uL", "4.0 - 11.0"),
                    Row("Platelet Count", "245", "10^3/uL", "150 - 450"),
                    Row("Fasting Glucose", "108", "mg/dL", "70 - 99", "H"),
                    Row("HbA1c", "5.9", "%", "4.0 - 5.6", "H"),
                    Row("Total Cholesterol", "221", "mg/dL", "< 200", "H"),
                    Row("LDL Cholesterol", "142", "mg/dL", "< 100", "H"),
                    Row("HDL Cholesterol", "44", "mg/dL", "> 40"),
                    Row("Triglycerides", "168", "mg/dL", "< 150", "H"),
                    Row("Vitamin D (25-OH)", "18", "ng/mL", "30 - 100", "L"),
                    Row("TSH", "2.1", "mIU/L", "0.4 - 4.0"),
                ],
            ),
            (
                "2026-05-20",
                [
                    Row("Hemoglobin", "13.8", "g/dL", "13.5 - 17.5"),
                    Row("Fasting Glucose", "101", "mg/dL", "70 - 99", "H"),
                    Row("HbA1c", "5.7", "%", "4.0 - 5.6", "H"),
                    Row("Total Cholesterol", "204", "mg/dL", "< 200", "H"),
                    Row("LDL Cholesterol", "128", "mg/dL", "< 100", "H"),
                    Row("HDL Cholesterol", "47", "mg/dL", "> 40"),
                    Row("Triglycerides", "141", "mg/dL", "< 150"),
                    Row("Vitamin D (25-OH)", "26", "ng/mL", "30 - 100", "L"),
                ],
            ),
            (
                "2026-09-18",
                [
                    Row("Hemoglobin", "14.2", "g/dL", "13.5 - 17.5"),
                    Row("WBC Count", "7.1", "10^3/uL", "4.0 - 11.0"),
                    Row("Fasting Glucose", "94", "mg/dL", "70 - 99"),
                    Row("HbA1c", "5.5", "%", "4.0 - 5.6"),
                    Row("Total Cholesterol", "189", "mg/dL", "< 200"),
                    Row("LDL Cholesterol", "112", "mg/dL", "< 100", "H"),
                    Row("HDL Cholesterol", "51", "mg/dL", "> 40"),
                    Row("Triglycerides", "122", "mg/dL", "< 150"),
                    Row("Vitamin D (25-OH)", "34", "ng/mL", "30 - 100"),
                    Row("ALT (SGPT)", "31", "U/L", "7 - 56"),
                    Row("Creatinine", "0.98", "mg/dL", "0.74 - 1.35"),
                ],
            ),
        ],
    },
    {
        "profile": {
            "display_name": "Meera (demo parent)",
            "relationship": "parent",
            "sex": "female",
            "birth_year": 1958,
        },
        "reports": [
            (
                "2026-02-02",
                [
                    Row("Hb", "11.2", "g/dL", "12.0 - 15.5", "L"),
                    Row("FBS", "6.4", "mmol/L", "3.9 - 5.5", "H"),
                    Row("S. Creatinine", "88", "umol/L", "53 - 92"),
                    Row("SGPT", "24", "U/L", "7 - 56"),
                    Row("Serum Ferritin", "9", "ng/mL", "11 - 307", "L"),
                    Row("Vitamin B12", "310", "pg/mL", "200 - 900"),
                    Row("TSH", "5.6", "mIU/L", "0.4 - 4.0", "H"),
                ],
            ),
            (
                "2026-08-11",
                [
                    Row("Hb", "12.1", "g/dL", "12.0 - 15.5"),
                    Row("FBS", "5.9", "mmol/L", "3.9 - 5.5", "H"),
                    Row("S. Creatinine", "84", "umol/L", "53 - 92"),
                    Row("Serum Ferritin", "24", "ng/mL", "11 - 307"),
                    Row("TSH", "3.4", "mIU/L", "0.4 - 4.0"),
                ],
            ),
        ],
    },
    {
        "profile": {
            "display_name": "Sam (demo child)",
            "relationship": "child",
            "sex": "unspecified",
            "birth_year": 2016,
        },
        "reports": [
            (
                "2026-06-30",
                [
                    Row("Hemoglobin", "12.4", "g/dL", "11.5 - 15.5"),
                    Row("Total Leucocyte Count", "12.6", "10^3/uL", "4.5 - 13.5"),
                    Row("Platelets", "310", "10^3/uL", "150 - 450"),
                    Row("Vitamin D", "22", "ng/mL", "30 - 100", "L"),
                ],
            ),
        ],
    },
]


def demo_report(rows: list[Row], date: str, patient: str, sex: str) -> SyntheticReport:
    return SyntheticReport(
        rows=rows, date=datetime.date.fromisoformat(date), patient=patient, sex=sex
    )
