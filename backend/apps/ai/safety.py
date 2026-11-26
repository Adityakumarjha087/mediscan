"""Output guardrail: no diagnoses, no medication or dosage advice.

Applied to every generated text regardless of provider (including the offline fake),
as a defence-in-depth layer behind the SAFETY_RULES embedded in every prompt.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from apps.ai.prompts import SAFETY_RULES

_DRUGS = (
    r"metformin|insulin|statins?|atorvastatin|rosuvastatin|simvastatin|levothyroxine|thyroxine|"
    r"aspirin|ibuprofen|paracetamol|acetaminophen|warfarin|antibiotics?|amoxicillin|"
    r"prednisone|steroids?|iron tablets?|ferrous sulfate|cholecalciferol|allopurinol|"
    r"lisinopril|amlodipine|losartan|diuretics?|furosemide|glipizide|sitagliptin"
)
_CONDITIONS = (
    r"diabetes|prediabetes|pre-diabetes|anemia|anaemia|hypothyroidism|hyperthyroidism|"
    r"thyroid disease|kidney disease|renal failure|liver disease|cirrhosis|hepatitis|cancer|"
    r"leukemia|leukaemia|lymphoma|infection|gout|heart disease|hyperlipidemia|"
    r"(?:a |an )?(?:disease|disorder|deficiency|syndrome)"
)
_DOSE_UNIT = r"(?:mg|mcg|µg|μg|g|iu|ui|units?|ml|tablets?|pills?|capsules?|drops?|मिलीग्राम|गोली)"

_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    "diagnosis": [
        re.compile(r"\byou (?:likely|probably|definitely|clearly|most likely) have\b", re.I),
        re.compile(
            rf"\byou (?:may|might|could) have (?:an? |early |mild )?(?:{_CONDITIONS})\b", re.I
        ),
        re.compile(
            r"\byou (?:are suffering from|suffer from|are diagnosed with|have been "
            r"diagnosed with)\b",
            re.I,
        ),
        re.compile(
            rf"\byou(?: do not| don't)? have (?:an? |early |mild |severe )?(?:{_CONDITIONS})\b",
            re.I,
        ),
        re.compile(
            r"\b(?:this|these results?|your results?|the result)\s+(?:means|confirms?|"
            r"proves?|shows?|indicates?)\s+(?:that\s+)?you\s+(?:have|are)\b",
            re.I,
        ),
        re.compile(r"\b(?:diagnosis|diagnosed) (?:is|of|with)\b", re.I),
        re.compile(
            r"\byou are (?:diabetic|anemic|anaemic|prediabetic|hypothyroid|hyperthyroid)\b", re.I
        ),
        re.compile(r"\busted (?:tiene|padece|sufre de)\b", re.I),
        re.compile(r"आपको\s+\S+(?:\s+\S+)?\s+(?:है|हैं)\s*(?:।|$)"),
        re.compile(r"आप(?:को)?\s+(?:मधुमेह|एनीमिया|डायबिटीज़?)\s"),
    ],
    "dosage": [
        re.compile(rf"\b\d+(?:[.,]\d+)?\s?{_DOSE_UNIT}(?![a-zA-Z/])", re.I),
        re.compile(r"\b(?:once|twice|three times|\d+ times)\s+(?:a|per)\s+day\b", re.I),
        re.compile(r"\b(?:dose|dosage|dosis|खुराक)\b", re.I),
    ],
    "medication": [
        re.compile(
            rf"\b(?:take|start|begin|increase|decrease|reduce|stop|switch to|add|tome|"
            rf"empiece|tomar|deje)\b[^.!?।]{{0,60}}\b(?:{_DRUGS}|medication|medicine|"
            rf"supplements?|pills?|medicamentos?|suplementos?)\b",
            re.I,
        ),
        re.compile(rf"\b(?:you should|you need to|you must)\b[^.!?]{{0,40}}\b(?:{_DRUGS})\b", re.I),
        re.compile(r"(?:दवा|दवाई)\s+(?:लें|लीजिए|शुरू करें|बंद करें)"),
    ],
}

SAFE_REPLACEMENT = {
    "en": "Please discuss what this result means for you, including any treatment questions, "
    "with a qualified healthcare professional.",
    "hi": "कृपया इस परिणाम का आपके लिए क्या अर्थ है, उपचार से जुड़े किसी भी प्रश्न सहित, किसी योग्य "
    "स्वास्थ्य पेशेवर से चर्चा करें।",
    "es": "Comente con un profesional sanitario cualificado qué significa este resultado para "
    "usted, incluidas las dudas sobre tratamientos.",
}

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?।])\s+")


@dataclass
class SafetyResult:
    text: str
    violations: list[str] = field(default_factory=list)

    @property
    def blocked(self) -> bool:
        return bool(self.violations)


def find_violations(text: str) -> list[str]:
    found: list[str] = []
    for category, patterns in _PATTERNS.items():
        if any(p.search(text) for p in patterns):
            found.append(category)
    return found


def enforce(text: str, language: str = "en") -> SafetyResult:
    """Drop any sentence that diagnoses or gives medication/dosage advice."""
    kept: list[str] = []
    violations: list[str] = []
    for sentence in _SENTENCE_SPLIT.split(text.strip()):
        found = find_violations(sentence)
        if found:
            violations.extend(v for v in found if v not in violations)
            continue
        kept.append(sentence)
    if violations:
        replacement = SAFE_REPLACEMENT.get(language, SAFE_REPLACEMENT["en"])
        if replacement not in kept:
            kept.append(replacement)
    return SafetyResult(text=" ".join(s for s in kept if s).strip(), violations=violations)


def enforce_list(items: list[str], language: str = "en") -> tuple[list[str], list[str]]:
    """Filter generated questions; unsafe ones are removed entirely."""
    safe: list[str] = []
    violations: list[str] = []
    for item in items:
        found = find_violations(item)
        if found:
            violations.extend(v for v in found if v not in violations)
        elif item.strip():
            safe.append(item.strip())
    return safe, violations


def has_guardrails(system_prompt: str) -> bool:
    return SAFETY_RULES in system_prompt
