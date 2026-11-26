"""RAG-grounded explanations and doctor questions, cached per language."""

from __future__ import annotations

from typing import Any

from apps.ai.languages import normalize_language
from apps.ai.service import doctor_questions, explain_result
from apps.ai.types import AbnormalFinding, ExplainContext, QuestionsContext
from apps.core.models import AuditLog, audit
from apps.medical.rag import retrieve
from apps.reports.models import LabReport, ReportInsight, ResultExplanation, TestResult


def _explain(result: TestResult, language: str) -> ResultExplanation:
    biomarker = result.biomarker
    name_en = result.display_name
    query = f"{name_en} {result.flag} result meaning"
    chunks = retrieve(query, biomarker=biomarker, flag=result.flag, k=3)
    name = biomarker.localized_name(language) if biomarker else name_en
    ctx = ExplainContext(
        language=language,
        biomarker_name=name,
        value=result.numeric_value,
        unit=result.effective_unit,
        flag=result.flag,
        ref_low=result.ref_low,
        ref_high=result.ref_high,
        is_critical=result.is_critical,
        chunks=chunks,
    )
    generated = explain_result(ctx)
    if generated.violations:
        audit(
            AuditLog.Action.SAFETY_BLOCK,
            target=result,
            task="explain",
            violations=generated.violations,
            provider=generated.provider,
        )
    explanation, _ = ResultExplanation.objects.update_or_create(
        result=result,
        language=language,
        defaults={
            "text": generated.text,
            "citations": [c.citation(i) for i, c in enumerate(chunks, start=1)],
            "provider": generated.provider,
            "safety_violations": generated.violations,
        },
    )
    return explanation


def _questions(report: LabReport, results: list[TestResult], language: str) -> ReportInsight:
    findings = [
        AbnormalFinding(
            name=(r.biomarker.localized_name(language) if r.biomarker else r.display_name),
            value=r.numeric_value,
            unit=r.effective_unit,
            flag=r.flag,
            is_critical=r.is_critical,
        )
        for r in results
        if r.flag in ("low", "high")
    ]
    generated = doctor_questions(QuestionsContext(language=language, findings=findings))
    if generated.violations:
        audit(
            AuditLog.Action.SAFETY_BLOCK,
            target=report,
            task="questions",
            violations=generated.violations,
            provider=generated.provider,
        )
    insight, _ = ReportInsight.objects.update_or_create(  # type: ignore[misc]
        report=report,
        language=language,
        defaults={
            "questions": generated.items,
            "provider": generated.provider,
            "safety_violations": generated.violations,
        },
    )
    return insight


def ensure_insights(
    report: LabReport, language: str = "en", only_abnormal: bool = False
) -> dict[str, Any]:
    language = normalize_language(language)
    results = list(report.results.select_related("biomarker").prefetch_related("explanations"))
    explanations: dict[int, ResultExplanation] = {}
    for result in results:
        if only_abnormal and result.flag not in ("low", "high"):
            continue
        cached = next((e for e in result.explanations.all() if e.language == language), None)
        explanations[result.pk] = cached or _explain(result, language)
    insight = ReportInsight.objects.filter(report=report, language=language).first()
    if insight is None:
        insight = _questions(report, results, language)
    return {
        "language": language,
        "explanations": {
            str(pk): {"text": e.text, "citations": e.citations, "provider": e.provider}
            for pk, e in explanations.items()
        },
        "questions": insight.questions,
        "provider": insight.provider,
    }
