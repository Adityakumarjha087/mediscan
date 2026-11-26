"""Retrieval over the curated knowledge base (pgvector cosine distance)."""

from __future__ import annotations

from dataclasses import dataclass

from pgvector.django import CosineDistance

from apps.ai.embeddings import get_embedder
from apps.medical.models import Biomarker, KnowledgeChunk


@dataclass(frozen=True)
class RetrievedChunk:
    id: int
    title: str
    text: str
    source_name: str
    source_url: str
    kind: str
    score: float

    def citation(self, index: int) -> dict[str, object]:
        return {
            "index": index,
            "title": self.title,
            "source": self.source_name,
            "url": self.source_url,
            "snippet": self.text[:240],
        }


def retrieve(
    query: str, *, biomarker: Biomarker | None = None, flag: str | None = None, k: int = 3
) -> list[RetrievedChunk]:
    """Top-k chunks; restricted to the biomarker when known, then topped up with general text."""
    vector = get_embedder().embed([query])[0]
    qs = KnowledgeChunk.objects.annotate(distance=CosineDistance("embedding", vector))
    results: list[KnowledgeChunk] = []
    if biomarker is not None:
        scoped = qs.filter(biomarker=biomarker)
        preferred = {"low": "low", "high": "high"}.get(flag or "")
        ordered = list(scoped.order_by("distance")[:k])
        if preferred:
            ordered.sort(key=lambda c: (c.kind not in (preferred, "about"), c.distance))
            ordered = [c for c in ordered if c.kind in (preferred, "about")] or ordered
        results.extend(ordered[: max(1, k - 1)])
    remaining = k - len(results)
    if remaining > 0:
        results.extend(qs.filter(biomarker__isnull=True).order_by("distance")[:remaining])
    return [
        RetrievedChunk(
            id=c.pk,
            title=c.title,
            text=c.text,
            source_name=c.source_name,
            source_url=c.source_url,
            kind=c.kind,
            score=round(1.0 - float(c.distance), 4),  # type: ignore[attr-defined]
        )
        for c in results
    ]
