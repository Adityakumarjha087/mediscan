"""Curated reference dataset (biomarkers, ranges, unit conversions) + RAG knowledge base."""

from __future__ import annotations

from django.conf import settings
from django.db import models
from pgvector.django import HnswIndex, VectorField


class Biomarker(models.Model):
    code = models.SlugField(max_length=48, unique=True)
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=64)
    canonical_unit = models.CharField(max_length=24)
    aliases = models.JSONField(default=list)
    names_i18n = models.JSONField(default=dict)
    critical_low = models.FloatField(null=True, blank=True)
    critical_high = models.FloatField(null=True, blank=True)
    source_url = models.URLField(blank=True)

    class Meta:
        ordering = ["category", "name"]

    def __str__(self) -> str:
        return self.name

    def localized_name(self, language: str) -> str:
        names: dict[str, str] = self.names_i18n or {}
        return names.get(language) or self.name


class ReferenceRange(models.Model):
    class Sex(models.TextChoices):
        ANY = "any", "Any"
        MALE = "male", "Male"
        FEMALE = "female", "Female"

    biomarker = models.ForeignKey(Biomarker, on_delete=models.CASCADE, related_name="ranges")
    sex = models.CharField(max_length=8, choices=Sex.choices, default=Sex.ANY)
    low = models.FloatField(null=True, blank=True)
    high = models.FloatField(null=True, blank=True)
    source = models.CharField(max_length=200, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["biomarker", "sex"], name="uniq_range_per_sex"),
        ]

    def __str__(self) -> str:
        return f"{self.biomarker.code} {self.sex}: {self.low}-{self.high}"


class UnitConversion(models.Model):
    """canonical_value = value * factor + offset."""

    biomarker = models.ForeignKey(Biomarker, on_delete=models.CASCADE, related_name="conversions")
    from_unit = models.CharField(max_length=24)
    factor = models.FloatField()
    offset = models.FloatField(default=0.0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["biomarker", "from_unit"], name="uniq_conversion"),
        ]

    def __str__(self) -> str:
        return f"{self.biomarker.code}: {self.from_unit} x{self.factor}+{self.offset}"


class KnowledgeChunk(models.Model):
    class Kind(models.TextChoices):
        ABOUT = "about", "About"
        LOW = "low", "Low result"
        HIGH = "high", "High result"
        GENERAL = "general", "General"

    biomarker = models.ForeignKey(
        Biomarker, null=True, blank=True, on_delete=models.CASCADE, related_name="knowledge"
    )
    kind = models.CharField(max_length=16, choices=Kind.choices)
    title = models.CharField(max_length=200)
    text = models.TextField()
    source_name = models.CharField(max_length=200)
    source_url = models.URLField()
    language = models.CharField(max_length=8, default="en")
    embedding = VectorField(dimensions=settings.EMBEDDING_DIM)

    class Meta:
        indexes = [
            HnswIndex(
                name="knowledge_embedding_hnsw",
                fields=["embedding"],
                m=16,
                ef_construction=64,
                opclasses=["vector_cosine_ops"],
            ),
        ]

    def __str__(self) -> str:
        return self.title
