"""Request-scoped context: request id + structured access log."""

from __future__ import annotations

import re
import time
import uuid
from collections.abc import Callable

import structlog
from django.http import HttpRequest, HttpResponse

from apps.core.logging import get_logger

logger = get_logger("mediscan.request")

# Secrets that can appear in URLs: share tokens and email-verification keys.
_SECRET_PATHS = re.compile(r"(/api/public/shares/|/verify-email/)[^/]+")


def redact_path(path: str) -> str:
    return _SECRET_PATHS.sub(r"\1[redacted]", path)


class RequestContextMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        request.request_id = request_id  # type: ignore[attr-defined]
        start = time.perf_counter()
        response = self.get_response(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 1)
        response["X-Request-ID"] = request_id
        if request.path != "/api/health/":
            logger.info(
                "http_request",
                method=request.method,
                path=redact_path(request.path),
                status=response.status_code,
                duration_ms=duration_ms,
            )
        return response
