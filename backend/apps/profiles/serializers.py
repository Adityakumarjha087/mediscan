from __future__ import annotations

import datetime

from rest_framework import serializers

from apps.profiles.models import FamilyProfile


class FamilyProfileSerializer(serializers.ModelSerializer[FamilyProfile]):
    display_name = serializers.CharField(max_length=80)
    report_count = serializers.SerializerMethodField()

    class Meta:
        model = FamilyProfile
        fields = [
            "id",
            "display_name",
            "relationship",
            "sex",
            "birth_year",
            "report_count",
            "created_at",
        ]
        read_only_fields = ["id", "report_count", "created_at"]

    def get_report_count(self, obj: FamilyProfile) -> int:
        return obj.reports.count()

    def validate_birth_year(self, value: int | None) -> int | None:
        if value is not None and not (1900 <= value <= datetime.date.today().year):
            raise serializers.ValidationError("Birth year is out of range.")
        return value

    def validate_display_name(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name is required.")
        return value
