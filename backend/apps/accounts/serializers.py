from __future__ import annotations

from typing import Any

from django.contrib.auth import password_validation
from rest_framework import serializers

from apps.accounts.models import User
from apps.ai.languages import SUPPORTED_LANGUAGES


class UserSerializer(serializers.ModelSerializer[User]):
    email_verified = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "role",
            "preferred_language",
            "email_verified",
            "date_joined",
        ]
        read_only_fields = ["id", "email", "role", "email_verified", "date_joined"]

    def get_email_verified(self, obj: User) -> bool:
        from allauth.account.models import EmailAddress

        return EmailAddress.objects.filter(user=obj, verified=True).exists()

    def validate_preferred_language(self, value: str) -> str:
        if value not in SUPPORTED_LANGUAGES:
            raise serializers.ValidationError("Unsupported language.")
        return value


class RegisterSerializer(serializers.Serializer[dict[str, Any]]):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8, max_length=128)
    first_name = serializers.CharField(required=False, allow_blank=True, max_length=150)

    def validate_email(self, value: str) -> str:
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        password_validation.validate_password(
            attrs["password"], User(email=attrs["email"], first_name=attrs.get("first_name", ""))
        )
        return attrs


class LoginSerializer(serializers.Serializer[dict[str, Any]]):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class VerifyEmailSerializer(serializers.Serializer[dict[str, Any]]):
    key = serializers.CharField(max_length=256)


class ResendSerializer(serializers.Serializer[dict[str, Any]]):
    email = serializers.EmailField()


class RefreshSerializer(serializers.Serializer[dict[str, Any]]):
    refresh = serializers.CharField(required=False)


class DeleteAccountSerializer(serializers.Serializer[dict[str, Any]]):
    password = serializers.CharField(write_only=True, required=False, allow_blank=True)
    confirm = serializers.CharField()

    def validate_confirm(self, value: str) -> str:
        if value != "DELETE":
            raise serializers.ValidationError('Type "DELETE" to confirm.')
        return value
