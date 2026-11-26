from __future__ import annotations

from typing import TYPE_CHECKING

from rest_framework.exceptions import NotAuthenticated
from rest_framework.request import Request

if TYPE_CHECKING:
    from apps.accounts.models import User


def current_user(request: Request) -> User:
    """The authenticated user, typed as our concrete User model."""
    from apps.accounts.models import User

    user = request.user
    if not isinstance(user, User):
        raise NotAuthenticated()
    return user
