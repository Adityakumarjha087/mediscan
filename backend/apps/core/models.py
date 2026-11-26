"""Audit log: append-only record of security- and privacy-relevant events."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.db import models
from django.http import HttpRequest


class AuditLog(models.Model):
    class Action(models.TextChoices):
        LOGIN = "auth.login"
        LOGIN_FAILED = "auth.login_failed"
        LOGOUT = "auth.logout"
        REGISTER = "auth.register"
        EMAIL_VERIFIED = "auth.email_verified"
        PROFILE_CREATE = "profile.create"
        PROFILE_DELETE = "profile.delete"
        REPORT_UPLOAD = "report.upload"
        REPORT_VIEW = "report.view"
        REPORT_DELETE = "report.delete"
        REPORT_EXPORT = "report.export"
        SHARE_CREATE = "share.create"
        SHARE_REVOKE = "share.revoke"
        SHARE_VIEW = "share.view"
        ACCOUNT_EXPORT = "account.export"
        ACCOUNT_DELETE = "account.delete"
        SAFETY_BLOCK = "safety.block"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    actor_label = models.CharField(max_length=128, blank=True)
    action = models.CharField(max_length=32, choices=Action.choices, db_index=True)
    target_type = models.CharField(max_length=32, blank=True)
    target_id = models.CharField(max_length=64, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=256, blank=True)
    request_id = models.CharField(max_length=64, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.action} {self.actor_label}"


def client_ip(request: HttpRequest | None) -> str | None:
    if request is None:
        return None
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    ip = forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR")
    return ip or None


def audit(
    action: str,
    *,
    request: HttpRequest | None = None,
    actor: Any = None,
    target: models.Model | None = None,
    **metadata: Any,
) -> AuditLog:
    """Record an audit event. Never store health values in `metadata`."""
    user = actor
    if user is None and request is not None and getattr(request, "user", None) is not None:
        user = request.user if request.user.is_authenticated else None
    if user is not None and user.pk is None:  # e.g. the account was just deleted
        user = None
    return AuditLog.objects.create(
        actor=user,
        actor_label=f"user:{user.pk}" if user is not None else "anonymous",
        action=action,
        target_type=target._meta.model_name or "" if target is not None else "",
        target_id=str(target.pk) if target is not None else "",
        ip_address=client_ip(request),
        user_agent=(request.META.get("HTTP_USER_AGENT", "")[:256] if request else ""),
        request_id=getattr(request, "request_id", "") or "",
        metadata=metadata,
    )
