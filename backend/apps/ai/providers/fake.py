"""Deterministic offline provider: rule-based extraction + templated, grounded explanations.

It never calls a network service, so the whole app, seed data, tests and CI run with zero keys.
Real providers produce richer, fully translated text; the fake keeps the same contract.
"""

from __future__ import annotations

from typing import Any

from apps.ai.parsing import parse_lab_text
from apps.ai.providers.base import BaseLLMProvider
from apps.ai.types import (
    ExplainContext,
    ExtractionResult,
    ImageInput,
    LLMError,
    QuestionsContext,
)

_FLAG_WORDS = {
    "en": {"low": "below", "high": "above", "normal": "within", "unknown": "compared with"},
    "hi": {"low": "से कम", "high": "से अधिक", "normal": "के भीतर", "unknown": "की तुलना में"},
    "es": {
        "low": "por debajo del",
        "high": "por encima del",
        "normal": "dentro del",
        "unknown": "comparado con el",
    },
}

_TEMPLATES = {
    "en": {
        "position": "Your result of {value} {unit} is {flag_word} the reference range ({range}).",
        "normal_note": "Results inside the range are typical for most people [1].",
        "critical": "This value is far outside the usual range, so it is a good idea to contact "
        "a healthcare professional promptly.",
        "close": "Only a clinician who knows your history can say what it means for you.",
    },
    "hi": {
        "position": "{name}: आपका परिणाम {value} {unit} संदर्भ सीमा ({range}) {flag_word} है।",
        "about": "यह जाँच बताती है कि रक्त में {name} का स्तर कितना है [1]।",
        "low": "कम परिणाम के कई सामान्य कारण हो सकते हैं, जैसे भोजन, पानी की मात्रा, दवाइयाँ या "
        "प्रयोगशालाओं के बीच अंतर [2]।",
        "high": "अधिक परिणाम के कई सामान्य कारण हो सकते हैं, जैसे भोजन, पानी की मात्रा, व्यायाम, "
        "दवाइयाँ या प्रयोगशालाओं के बीच अंतर [2]।",
        "normal_note": "सीमा के भीतर के परिणाम अधिकांश लोगों के लिए सामान्य माने जाते हैं [1]।",
        "critical": "यह मान सामान्य सीमा से काफ़ी बाहर है, इसलिए जल्द ही किसी स्वास्थ्य पेशेवर से "
        "संपर्क करना अच्छा रहेगा।",
        "close": "इसका आपके लिए क्या अर्थ है, यह केवल आपका डॉक्टर ही बता सकता है।",
    },
    "es": {
        "position": "{name}: su resultado de {value} {unit} está {flag_word} rango de referencia "
        "({range}).",
        "about": "Esta prueba mide el nivel de {name} en la sangre [1].",
        "low": "Un valor bajo puede deberse a muchos factores comunes, como la alimentación, la "
        "hidratación, los medicamentos o las diferencias entre laboratorios [2].",
        "high": "Un valor alto puede deberse a muchos factores comunes, como la alimentación, la "
        "hidratación, el ejercicio, los medicamentos o las diferencias entre "
        "laboratorios [2].",
        "normal_note": "Los resultados dentro del rango son habituales en la mayoría de las "
        "personas [1].",
        "critical": "Este valor está muy fuera del rango habitual, por lo que conviene contactar "
        "pronto con un profesional sanitario.",
        "close": "Solo su médico, que conoce su historia, puede decir qué significa para usted.",
    },
}

_QUESTIONS = {
    "en": {
        "low": "My {name} was lower than the reference range ({value} {unit}). What could be "
        "contributing to this in my case?",
        "high": "My {name} was higher than the reference range ({value} {unit}). What could be "
        "contributing to this in my case?",
        "abnormal": "My {name} result was flagged ({value} {unit}). How should I understand it?",
        "repeat": "Should any of these tests be repeated, and when would be a good time?",
        "lifestyle": "Are there everyday factors, such as food, sleep or activity, that could "
        "affect these results?",
        "related": "Are there other tests that would help explain these results?",
        "critical": "One of my results was far outside the range. How soon should we discuss it?",
        "none": "All my results were within the reference ranges. Is there anything I should "
        "keep monitoring over time?",
    },
    "hi": {
        "low": "मेरा {name} संदर्भ सीमा से कम था ({value} {unit})। मेरे मामले में इसके पीछे क्या "
        "कारण हो सकते हैं?",
        "high": "मेरा {name} संदर्भ सीमा से अधिक था ({value} {unit})। मेरे मामले में इसके पीछे "
        "क्या कारण हो सकते हैं?",
        "abnormal": "मेरे {name} परिणाम को चिह्नित किया गया ({value} {unit})। मुझे इसे कैसे समझना चाहिए?",
        "repeat": "क्या इनमें से किसी जाँच को दोबारा करवाना चाहिए, और कब?",
        "lifestyle": "क्या भोजन, नींद या गतिविधि जैसे रोज़मर्रा के कारक इन परिणामों को प्रभावित कर सकते हैं?",
        "related": "क्या कोई और जाँच इन परिणामों को समझने में मदद करेगी?",
        "critical": "मेरा एक परिणाम सीमा से काफ़ी बाहर था। हमें इस पर कितनी जल्दी बात करनी चाहिए?",
        "none": "मेरे सभी परिणाम संदर्भ सीमा के भीतर थे। क्या मुझे समय के साथ किसी चीज़ पर नज़र रखनी चाहिए?",
    },
    "es": {
        "low": "Mi {name} estaba por debajo del rango de referencia ({value} {unit}). ¿Qué podría "
        "estar influyendo en mi caso?",
        "high": "Mi {name} estaba por encima del rango de referencia ({value} {unit}). ¿Qué "
        "podría estar influyendo en mi caso?",
        "abnormal": "Mi resultado de {name} salió marcado ({value} {unit}). ¿Cómo debo entenderlo?",
        "repeat": "¿Conviene repetir alguna de estas pruebas y cuándo?",
        "lifestyle": "¿Hay factores cotidianos, como la alimentación, el sueño o la actividad, "
        "que puedan afectar estos resultados?",
        "related": "¿Hay otras pruebas que ayudarían a entender estos resultados?",
        "critical": "Uno de mis resultados estaba muy fuera del rango. ¿Con qué rapidez "
        "deberíamos comentarlo?",
        "none": "Todos mis resultados estaban dentro de los rangos de referencia. ¿Hay algo que "
        "deba vigilar con el tiempo?",
    },
}


class FakeProvider(BaseLLMProvider):
    name = "fake"
    model = "rule-based-v1"
    supports_vision = False

    def complete(
        self,
        *,
        system: str,
        user: str,
        images: list[ImageInput] | None = None,
        json_schema: dict[str, Any] | None = None,
        max_tokens: int = 2048,
    ) -> str:
        raise LLMError("The fake provider only implements task-level methods")

    def extract_lab_report(self, text: str, images: list[ImageInput]) -> ExtractionResult:
        if not text.strip():
            raise LLMError("No text could be read from the document (OCR unavailable or empty).")
        return parse_lab_text(text, method="rule-based")

    def explain(self, ctx: ExplainContext) -> str:
        lang = ctx.language if ctx.language in _TEMPLATES else "en"
        t = _TEMPLATES[lang]
        fmt = {
            "name": ctx.biomarker_name,
            "value": f"{ctx.value:g}",
            "unit": ctx.unit,
            "range": ctx.range_text(),
            "flag_word": _FLAG_WORDS[lang].get(ctx.flag, _FLAG_WORDS[lang]["unknown"]),
        }
        parts: list[str] = []
        if lang == "en":
            about = next((c for c in ctx.chunks if c.kind == "about"), None)
            if about is not None:
                parts.append(f"{about.text} [{ctx.chunks.index(about) + 1}]")
            parts.append(t["position"].format(**fmt))
            flag_chunk = next((c for c in ctx.chunks if c.kind == ctx.flag), None)
            if flag_chunk is not None:
                parts.append(f"{flag_chunk.text} [{ctx.chunks.index(flag_chunk) + 1}]")
            elif ctx.flag == "normal":
                parts.append(t["normal_note"])
        else:
            parts.append(t["about"].format(**fmt))
            parts.append(t["position"].format(**fmt))
            parts.append(t[ctx.flag] if ctx.flag in ("low", "high") else t["normal_note"])
        if ctx.is_critical:
            parts.append(t["critical"])
        parts.append(t["close"])
        return " ".join(parts)

    def doctor_questions(self, ctx: QuestionsContext) -> list[str]:
        lang = ctx.language if ctx.language in _QUESTIONS else "en"
        q = _QUESTIONS[lang]
        if not ctx.findings:
            return [q["none"], q["lifestyle"]]
        questions: list[str] = []
        if any(f.is_critical for f in ctx.findings):
            questions.append(q["critical"])
        for finding in ctx.findings[:5]:
            template = q.get(finding.flag, q["abnormal"])
            questions.append(
                template.format(name=finding.name, value=f"{finding.value:g}", unit=finding.unit)
            )
        questions.extend([q["repeat"], q["lifestyle"], q["related"]])
        return questions
