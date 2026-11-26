"""User-facing disclaimer text, kept in one place so every surface shows the same words."""

DISCLAIMER = (
    "MediScan is an educational tool and does NOT provide medical advice, diagnosis or "
    "treatment. Reference ranges vary between laboratories. Always discuss your results "
    "with a qualified healthcare professional."
)

DISCLAIMERS_BY_LANGUAGE = {
    "en": DISCLAIMER,
    "hi": (
        "MediScan केवल शैक्षिक उपकरण है और चिकित्सा सलाह, निदान या उपचार प्रदान नहीं करता। "
        "संदर्भ सीमाएँ प्रयोगशालाओं के बीच भिन्न होती हैं। अपने परिणामों पर हमेशा किसी योग्य "
        "स्वास्थ्य पेशेवर से चर्चा करें।"
    ),
    "es": (
        "MediScan es una herramienta educativa y NO ofrece consejo médico, diagnóstico ni "
        "tratamiento. Los rangos de referencia varían entre laboratorios. Comente siempre sus "
        "resultados con un profesional sanitario cualificado."
    ),
}
