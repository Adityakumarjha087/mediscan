from django.contrib import admin

from apps.medical.models import Biomarker, KnowledgeChunk, ReferenceRange, UnitConversion


class RangeInline(admin.TabularInline):
    model = ReferenceRange
    extra = 0


class ConversionInline(admin.TabularInline):
    model = UnitConversion
    extra = 0


@admin.register(Biomarker)
class BiomarkerAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "category", "canonical_unit"]
    search_fields = ["name", "code"]
    inlines = [RangeInline, ConversionInline]


@admin.register(KnowledgeChunk)
class KnowledgeChunkAdmin(admin.ModelAdmin):
    list_display = ["title", "kind", "biomarker", "source_url"]
    exclude = ["embedding"]
