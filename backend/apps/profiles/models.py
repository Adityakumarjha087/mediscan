from __future__ import annotations

from django.conf import settings
from django.db import models

from apps.core.encryption import EncryptedTextField


class FamilyProfile(models.Model):
    """A person whose reports are managed by an account (self, child, parent...)."""

    class Relationship(models.TextChoices):
        SELF = "self", "Self"
        PARTNER = "partner", "Partner"
        CHILD = "child", "Child"
        PARENT = "parent", "Parent"
        OTHER = "other", "Other"

    class Sex(models.TextChoices):
        FEMALE = "female", "Female"
        MALE = "male", "Male"
        UNSPECIFIED = "unspecified", "Unspecified"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profiles"
    )
    display_name = EncryptedTextField()
    relationship = models.CharField(
        max_length=16, choices=Relationship.choices, default=Relationship.OTHER
    )
    sex = models.CharField(max_length=16, choices=Sex.choices, default=Sex.UNSPECIFIED)
    birth_year = models.PositiveSmallIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self) -> str:
        return f"Profile {self.pk} ({self.relationship})"
