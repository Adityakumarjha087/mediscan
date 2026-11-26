"""Idempotent loader for the curated reference dataset and RAG knowledge base."""

from __future__ import annotations

from django.db import transaction

from apps.ai.embeddings import get_embedder
from apps.medical.models import Biomarker, KnowledgeChunk, ReferenceRange, UnitConversion
from apps.medical.reference_data import BIOMARKERS, GENERAL_KNOWLEDGE, SOURCE_NAME


@transaction.atomic
def sync_reference_data() -> dict[str, int]:
    embedder = get_embedder()
    chunks: list[KnowledgeChunk] = []
    for spec in BIOMARKERS:
        biomarker, _ = Biomarker.objects.update_or_create(
            code=spec.code,
            defaults={
                "name": spec.name,
                "category": spec.category,
                "canonical_unit": spec.unit,
                "aliases": list(spec.aliases),
                "names_i18n": spec.names_i18n,
                "critical_low": spec.critical_low,
                "critical_high": spec.critical_high,
                "source_url": spec.source_url,
            },
        )
        for rng in spec.ranges:
            ReferenceRange.objects.update_or_create(
                biomarker=biomarker,
                sex=rng.sex,
                defaults={"low": rng.low, "high": rng.high, "source": SOURCE_NAME},
            )
        for conv in spec.conversions:
            UnitConversion.objects.update_or_create(
                biomarker=biomarker,
                from_unit=conv.unit,
                defaults={"factor": conv.factor, "offset": conv.offset},
            )
        for kind, text, title in (
            (KnowledgeChunk.Kind.ABOUT, spec.about, f"What is {spec.name}?"),
            (KnowledgeChunk.Kind.LOW, spec.low, f"Low {spec.name}"),
            (KnowledgeChunk.Kind.HIGH, spec.high, f"High {spec.name}"),
        ):
            chunks.append(
                KnowledgeChunk(
                    biomarker=biomarker,
                    kind=kind,
                    title=title,
                    text=text,
                    source_name=SOURCE_NAME,
                    source_url=spec.source_url,
                )
            )
    for title, text, url in GENERAL_KNOWLEDGE:
        chunks.append(
            KnowledgeChunk(
                biomarker=None,
                kind=KnowledgeChunk.Kind.GENERAL,
                title=title,
                text=text,
                source_name=SOURCE_NAME,
                source_url=url,
            )
        )
    vectors = embedder.embed([f"{c.title}. {c.text}" for c in chunks])
    for chunk, vector in zip(chunks, vectors, strict=True):
        chunk.embedding = vector
    KnowledgeChunk.objects.all().delete()
    KnowledgeChunk.objects.bulk_create(chunks)
    return {"biomarkers": len(BIOMARKERS), "chunks": len(chunks)}
