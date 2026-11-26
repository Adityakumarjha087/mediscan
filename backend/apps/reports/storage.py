"""Encrypted-at-rest blob storage for uploaded reports."""

from __future__ import annotations

import uuid
from pathlib import Path

from django.conf import settings

from apps.core.encryption import decrypt_bytes, encrypt_bytes


def _root() -> Path:
    root = Path(settings.MEDIA_ROOT) / "reports"
    root.mkdir(parents=True, exist_ok=True)
    return root


def save_blob(data: bytes) -> str:
    name = f"{uuid.uuid4().hex}.bin"
    (_root() / name).write_bytes(encrypt_bytes(data))
    return name


def load_blob(name: str) -> bytes:
    return decrypt_bytes((_root() / Path(name).name).read_bytes())


def delete_blob(name: str) -> None:
    path = _root() / Path(name).name
    path.unlink(missing_ok=True)
