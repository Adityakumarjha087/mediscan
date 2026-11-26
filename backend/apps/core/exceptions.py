"""Global API error handling: one consistent JSON error envelope."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler

from apps.core.logging import get_logger

logger = get_logger("mediscan.errors")


class DomainError(exceptions.APIException):
    """Business-rule violation surfaced to clients as 400/409/422."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "domain_error"
    default_detail = "The request could not be processed."


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    if isinstance(exc, DjangoValidationError):
        exc = exceptions.ValidationError(
            detail=exc.message_dict if hasattr(exc, "error_dict") else exc.messages
        )
    elif isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, PermissionDenied):
        exc = exceptions.PermissionDenied()

    response = exception_handler(exc, context)
    request = context.get("request")
    request_id = getattr(request, "request_id", None) if request else None

    if response is None:
        logger.exception("unhandled_exception", exc_type=type(exc).__name__)
        return Response(
            {
                "error": {
                    "code": "server_error",
                    "message": "An unexpected error occurred.",
                    "request_id": request_id,
                }
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    if isinstance(exc, exceptions.APIException):
        code = exc.get_codes()
        code_str = code if isinstance(code, str) else "invalid"
        detail = response.data
        message = (
            detail.get("detail")
            if isinstance(detail, dict) and "detail" in detail
            else "Validation failed."
            if code_str == "invalid"
            else str(exc.detail)
        )
        payload: dict[str, Any] = {
            "code": code_str,
            "message": str(message),
            "request_id": request_id,
        }
        if isinstance(exc, exceptions.ValidationError):
            payload["fields"] = detail
        response.data = {"error": payload}
    return response
