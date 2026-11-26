"""Fail-fast configuration validation, executed when Django starts (AppConfig.ready)."""

from __future__ import annotations

from typing import Any

from cryptography.fernet import Fernet
from django.core.exceptions import ImproperlyConfigured

DEV_SECRET_PREFIXES = ("dev-insecure", "compose-dev", "change-me", "build-only")
PROVIDER_KEYS = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "gemini": "GEMINI_API_KEY",
}


def collect_errors(s: Any) -> list[str]:
    errors: list[str] = []
    for key in [k.strip() for k in (s.FIELD_ENCRYPTION_KEY or "").split(",") if k.strip()]:
        try:
            Fernet(key.encode())
        except (ValueError, TypeError):
            errors.append("FIELD_ENCRYPTION_KEY must be url-safe base64 Fernet key(s)")
            break
    provider = (s.LLM_PROVIDER or "").lower()
    if provider not in {"fake", "ollama", *PROVIDER_KEYS}:
        errors.append(f"LLM_PROVIDER '{s.LLM_PROVIDER}' is not supported")
    elif provider in PROVIDER_KEYS and not getattr(s, PROVIDER_KEYS[provider], ""):
        errors.append(f"LLM_PROVIDER={provider} requires {PROVIDER_KEYS[provider]}")
    if s.EMBEDDING_PROVIDER not in {"hashing", "openai"}:
        errors.append("EMBEDDING_PROVIDER must be 'hashing' or 'openai'")
    if s.SHARE_LINK_MAX_HOURS < 1 or s.MAX_UPLOAD_BYTES < 1024:
        errors.append("SHARE_LINK_MAX_HOURS and MAX_UPLOAD_BYTES must be positive")

    if s.APP_ENV == "production":
        if s.DEBUG:
            errors.append("DJANGO_DEBUG must be false in production")
        if s.SECRET_KEY.startswith(DEV_SECRET_PREFIXES) or len(s.SECRET_KEY) < 50:
            errors.append("DJANGO_SECRET_KEY must be a unique value of 50+ characters")
        if not s.FIELD_ENCRYPTION_KEY:
            errors.append("FIELD_ENCRYPTION_KEY is required in production")
        if not s.SECURE_SSL:
            errors.append("DJANGO_SECURE_SSL must be true in production (HTTPS only)")
        if "*" in s.ALLOWED_HOSTS:
            errors.append("DJANGO_ALLOWED_HOSTS must not contain '*'")
        if any(not o.startswith("https://") for o in s.CORS_ALLOWED_ORIGINS):
            errors.append("CORS_ALLOWED_ORIGINS must be https:// origins in production")
    return errors


def validate_settings(s: Any) -> None:
    errors = collect_errors(s)
    if errors:
        raise ImproperlyConfigured("Invalid MediScan configuration:\n- " + "\n- ".join(errors))
