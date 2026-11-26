from __future__ import annotations

import contextlib
import hashlib
from typing import Any

from allauth.account.models import EmailAddress, EmailConfirmationHMAC
from django.conf import settings
from django.contrib.auth import authenticate
from django.db import transaction
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts import serializers as s
from apps.accounts.models import User
from apps.accounts.tokens import clear_refresh_cookie, issue_tokens, set_refresh_cookie
from apps.core.auth import current_user
from apps.core.logging import get_logger
from apps.core.models import AuditLog, audit

logger = get_logger("mediscan.auth")


def _send_verification(request: HttpRequest, user: User) -> None:
    address, _ = EmailAddress.objects.get_or_create(
        user=user, email=user.email, defaults={"primary": True, "verified": False}
    )
    if not address.verified:
        EmailConfirmationHMAC(address).send(request, signup=True)


def _refresh_from(request: Request) -> str | None:
    data = request.data if isinstance(request.data, dict) else {}
    raw = data.get("refresh") or request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
    return str(raw) if raw else None


def _token_response(user: User, status_code: int = 200) -> Response:
    tokens = issue_tokens(user)
    response = Response(
        {
            "access": tokens["access"],
            "refresh": tokens["refresh"],
            "user": s.UserSerializer(user).data,
        },
        status=status_code,
    )
    set_refresh_cookie(response, tokens["refresh"])
    return response


class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    @extend_schema(request=s.RegisterSerializer, responses={201: dict})
    def post(self, request: Request) -> Response:
        serializer = s.RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            user = User.objects.create_user(
                email=data["email"],
                password=data["password"],
                first_name=data.get("first_name", ""),
            )
            from apps.profiles.models import FamilyProfile

            FamilyProfile.objects.create(
                owner=user,
                display_name=data.get("first_name") or "Me",
                relationship=FamilyProfile.Relationship.SELF,
            )
        _send_verification(request._request, user)
        audit(AuditLog.Action.REGISTER, request=request._request, actor=user, target=user)
        return Response(
            {
                "detail": "Account created. Check your email to verify your address.",
                "email": user.email,
            },
            status=status.HTTP_201_CREATED,
        )


class VerifyEmailView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    @extend_schema(request=s.VerifyEmailSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        serializer = s.VerifyEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        confirmation = EmailConfirmationHMAC.from_key(serializer.validated_data["key"])
        if confirmation is None:
            raise ValidationError({"key": ["Invalid or expired verification link."]})
        confirmation.confirm(request._request)
        user = confirmation.email_address.user
        audit(AuditLog.Action.EMAIL_VERIFIED, request=request._request, actor=user, target=user)
        return Response({"detail": "Email verified. You can now sign in."})


class ResendVerificationView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    @extend_schema(request=s.ResendSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        serializer = s.ResendSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(email__iexact=serializer.validated_data["email"]).first()
        if user is not None:
            _send_verification(request._request, user)
        # Same response either way to avoid account enumeration.
        return Response({"detail": "If the account exists, a verification email was sent."})


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    @extend_schema(request=s.LoginSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        serializer = s.LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        user = authenticate(
            request._request, email=email, password=serializer.validated_data["password"]
        )
        if user is None or not isinstance(user, User):
            audit(
                AuditLog.Action.LOGIN_FAILED,
                request=request._request,
                email_hash=hashlib.sha256(email.encode()).hexdigest()[:16],
            )
            raise AuthenticationFailed("Invalid email or password.")
        if not EmailAddress.objects.filter(user=user, verified=True).exists():
            raise PermissionDenied(
                detail="Please verify your email address before signing in.",
                code="email_not_verified",
            )
        audit(AuditLog.Action.LOGIN, request=request._request, actor=user, target=user)
        return _token_response(user)


class RefreshView(APIView):
    """Rotates the refresh token (cookie or body) and returns a new access token."""

    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_scope = "auth"

    @extend_schema(request=s.RefreshSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        raw = _refresh_from(request)
        if not raw:
            return Response(
                {"error": {"code": "no_refresh_token", "message": "No refresh token supplied."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        try:
            old = RefreshToken(raw)  # type: ignore[arg-type]
            user = User.objects.get(pk=old["user_id"], is_active=True)
            old.blacklist()
        except (TokenError, User.DoesNotExist, KeyError) as exc:
            response = Response(
                {"error": {"code": "token_not_valid", "message": "Session expired."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            clear_refresh_cookie(response)
            logger.info("refresh_rejected", reason=type(exc).__name__)
            return response
        return _token_response(user)


class LogoutView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []

    @extend_schema(request=s.RefreshSerializer, responses={204: None})
    def post(self, request: Request) -> Response:
        raw = _refresh_from(request)
        if raw:
            with contextlib.suppress(TokenError):
                RefreshToken(raw).blacklist()  # type: ignore[arg-type]
        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_refresh_cookie(response)
        return response


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=s.UserSerializer)
    def get(self, request: Request) -> Response:
        return Response(s.UserSerializer(current_user(request)).data)

    @extend_schema(request=s.UserSerializer, responses=s.UserSerializer)
    def patch(self, request: Request) -> Response:
        serializer = s.UserSerializer(current_user(request), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class AuthProvidersView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        google = bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)
        return Response(
            {
                "email": True,
                "google": google,
                "google_login_url": "/accounts/google/login/" if google else None,
            }
        )


def social_complete(request: HttpRequest) -> HttpResponse:
    """Landing point after allauth's Google OAuth flow: swap the session for JWTs."""
    user = request.user
    if not user.is_authenticated or not isinstance(user, User):
        return HttpResponseRedirect(f"{settings.FRONTEND_URL}/login?error=social")
    tokens = issue_tokens(user)
    from django.contrib.auth import logout

    logout(request)  # the SPA uses JWTs, not the server session
    audit(AuditLog.Action.LOGIN, request=request, actor=user, target=user, method="google")
    target = f"{settings.FRONTEND_URL}/auth/callback#access={tokens['access']}"
    response = HttpResponseRedirect(target)
    response.set_cookie(
        settings.REFRESH_COOKIE_NAME,
        tokens["refresh"],
        httponly=True,
        secure=settings.SECURE_SSL,
        samesite="Lax",
        path=settings.REFRESH_COOKIE_PATH,
    )
    return response


class AccountView(APIView):
    """Privacy by design: full data export and irreversible account deletion."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "auth"

    @extend_schema(
        parameters=[OpenApiParameter("format", str, enum=["json"])],
        responses={200: dict},
        operation_id="account_export",
    )
    def get(self, request: Request) -> Response:
        from apps.reports.services.export import build_account_export

        user = request.user
        assert isinstance(user, User)
        audit(AuditLog.Action.ACCOUNT_EXPORT, request=request._request, target=user)
        response = Response(build_account_export(user))
        response["Content-Disposition"] = 'attachment; filename="mediscan-export.json"'
        return response

    @extend_schema(request=s.DeleteAccountSerializer, responses={204: None})
    def delete(self, request: Request) -> Response:
        user = request.user
        assert isinstance(user, User)
        serializer = s.DeleteAccountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        password = serializer.validated_data.get("password") or ""
        if user.has_usable_password() and not user.check_password(password):
            raise ValidationError({"password": ["Password is incorrect."]})
        stats = _delete_user(user)
        audit(AuditLog.Action.ACCOUNT_DELETE, request=request._request, actor=None, **stats)
        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_refresh_cookie(response)
        return response


def _delete_user(user: User) -> dict[str, Any]:
    from apps.reports.models import LabReport

    reports = list(LabReport.objects.filter(profile__owner=user))
    with transaction.atomic():
        for report in reports:
            report.delete()  # removes encrypted file via model.delete
        user_id = user.pk
        # keep the security trail but drop the link to the person (pseudonymise)
        AuditLog.objects.filter(actor=user).update(actor=None, actor_label="deleted-user")
        user.delete()
    return {"deleted_user": user_id, "deleted_reports": len(reports)}
