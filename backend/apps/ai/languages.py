SUPPORTED_LANGUAGES: dict[str, str] = {
    "en": "English",
    "hi": "Hindi",
    "es": "Spanish",
}


def normalize_language(code: str | None) -> str:
    code = (code or "en").lower()[:2]
    return code if code in SUPPORTED_LANGUAGES else "en"
