"""Unit-string normalisation (lab reports spell units in many ways)."""

from __future__ import annotations

import re

_SYNONYMS: dict[str, str] = {
    "mg/dl": "mg/dL",
    "mg%": "mg/dL",
    "mg/100ml": "mg/dL",
    "g/dl": "g/dL",
    "gm/dl": "g/dL",
    "gms/dl": "g/dL",
    "gm%": "g/dL",
    "g%": "g/dL",
    "g/l": "g/L",
    "mmol/l": "mmol/L",
    "mmol/mol": "mmol/mol",
    "meq/l": "mEq/L",
    "µmol/l": "µmol/L",
    "nmol/l": "nmol/L",
    "pmol/l": "pmol/L",
    "ng/ml": "ng/mL",
    "pg/ml": "pg/mL",
    "µg/l": "µg/L",
    "µg/dl": "µg/dL",
    "u/l": "U/L",
    "iu/l": "U/L",
    "units/l": "U/L",
    "µkat/l": "µkat/L",
    "miu/l": "mIU/L",
    "µiu/ml": "mIU/L",
    "miu/ml": "mIU/mL",
    "fl": "fL",
    "%": "%",
    "l/l": "L/L",
    "10^3/µl": "10^3/µL",
    "x10^3/µl": "10^3/µL",
    "10*3/µl": "10^3/µL",
    "10e3/µl": "10^3/µL",
    "k/µl": "10^3/µL",
    "thou/µl": "10^3/µL",
    "thou/mm3": "10^3/µL",
    "10^3/mm3": "10^3/µL",
    "10^9/l": "10^9/L",
    "x10^9/l": "10^9/L",
    "10*9/l": "10^9/L",
    "10^6/µl": "10^6/µL",
    "x10^6/µl": "10^6/µL",
    "10*6/µl": "10^6/µL",
    "m/µl": "10^6/µL",
    "mill/µl": "10^6/µL",
    "million/µl": "10^6/µL",
    "million/mm3": "10^6/µL",
    "10^6/mm3": "10^6/µL",
    "10^12/l": "10^12/L",
    "x10^12/l": "10^12/L",
    "10*12/l": "10^12/L",
    "/µl": "/µL",
    "/cumm": "/µL",
    "cells/µl": "/µL",
    "cells/cumm": "/µL",
    "/mm3": "/µL",
    "lakh/µl": "lakh/µL",
    "lakhs/cumm": "lakh/µL",
    "lakh/cumm": "lakh/µL",
    "lakh/mm3": "lakh/µL",
}


def normalize_unit(raw: str | None) -> str:
    """Return a canonical spelling for a unit, or the cleaned input if unknown."""
    if not raw:
        return ""
    unit = raw.strip().replace(" ", "").replace("³", "3").replace("×", "x")
    unit = unit.rstrip(".,;")
    lowered = unit.lower()
    # Normalise any micro prefix after "/" or at start: uL, μL, mcL -> µl
    lowered = re.sub(r"(^|/)(?:u|μ|µ|mc)(?=[a-z])", lambda m: f"{m.group(1)}µ", lowered)
    # Common OCR confusion: lowercase "l" read instead of capital "I" in IU units.
    lowered = re.sub(r"(^|m|µ)lu/", lambda m: f"{m.group(1)}iu/", lowered)
    if lowered in _SYNONYMS:
        return _SYNONYMS[lowered]
    # tolerate missing caret: 10 3/ul -> 10^3/µl
    caretless = re.sub(r"^x?10(\d+)/", r"10^\1/", lowered)
    if caretless in _SYNONYMS:
        return _SYNONYMS[caretless]
    return unit
