"""Field-level and file-level encryption for health data (Fernet / AES-128-CBC + HMAC).

`FIELD_ENCRYPTION_KEY` may contain several comma-separated Fernet keys; the first
one encrypts, all of them decrypt (MultiFernet), which enables key rotation.
"""

from __future__ import annotations

import base64
import hashlib
import json
from functools import lru_cache
from typing import Any

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models

from apps.core.logging import get_logger

logger = get_logger("mediscan.crypto")


@lru_cache(maxsize=1)
def _fernet() -> MultiFernet:
    raw = (settings.FIELD_ENCRYPTION_KEY or "").strip()
    if raw:
        keys = [Fernet(k.strip().encode()) for k in raw.split(",") if k.strip()]
    else:
        if not settings.DEBUG and not getattr(settings, "ALLOW_DERIVED_ENCRYPTION_KEY", True):
            raise ImproperlyConfigured("FIELD_ENCRYPTION_KEY must be set in production")
        logger.warning("field_encryption_key_derived_from_secret_key")
        digest = hashlib.sha256(f"mediscan-field-key:{settings.SECRET_KEY}".encode()).digest()
        keys = [Fernet(base64.urlsafe_b64encode(digest))]
    return MultiFernet(keys)


def reset_cipher_cache() -> None:
    _fernet.cache_clear()


def encrypt_bytes(data: bytes) -> bytes:
    return _fernet().encrypt(data)


def decrypt_bytes(token: bytes) -> bytes:
    return _fernet().decrypt(token)


def encrypt_str(value: str) -> str:
    return encrypt_bytes(value.encode("utf-8")).decode("ascii")


def decrypt_str(token: str) -> str:
    return decrypt_bytes(token.encode("ascii")).decode("utf-8")


class EncryptedTextField(models.TextField):
    """TextField whose value is transparently Fernet-encrypted in the database.

    Encrypted columns cannot be filtered or ordered on in SQL; that trade-off is
    accepted for health values (see docs/DECISIONS.md).
    """

    description = "Fernet-encrypted text"

    def get_prep_value(self, value: Any) -> Any:
        value = super().get_prep_value(value)
        if value is None or value == "":
            return value
        return encrypt_str(str(value))

    def from_db_value(self, value: Any, expression: Any, connection: Any) -> Any:
        if value is None or value == "":
            return value
        try:
            return decrypt_str(value)
        except (InvalidToken, ValueError):
            logger.error("field_decryption_failed", field=self.name)
            raise

    def to_python(self, value: Any) -> Any:
        return value


class EncryptedJSONField(models.TextField):
    """JSON payload stored as a Fernet token."""

    description = "Fernet-encrypted JSON"

    def get_prep_value(self, value: Any) -> Any:
        if value is None:
            return None
        return encrypt_str(json.dumps(value, separators=(",", ":"), sort_keys=True))

    def from_db_value(self, value: Any, expression: Any, connection: Any) -> Any:
        if value is None or value == "":
            return None
        return json.loads(decrypt_str(value))

    def to_python(self, value: Any) -> Any:
        if isinstance(value, str):
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return value
        return value

    def value_to_string(self, obj: Any) -> str:
        return json.dumps(self.value_from_object(obj))
