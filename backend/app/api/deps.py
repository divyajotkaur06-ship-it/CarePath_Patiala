"""Request dependencies: DB session, authentication and role checks."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import User, UserRole

_bearer = HTTPBearer(auto_error=False, description="JWT access token from /api/v1/auth/login")

DB = Annotated[Session, Depends(get_db)]


def _user_from_token(db: Session, credentials: HTTPAuthorizationCredentials | None) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Authentication required.", code="NOT_AUTHENTICATED")
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError("Your session has expired. Please sign in again.", code="TOKEN_EXPIRED")
    except (jwt.PyJWTError, ValueError, KeyError):
        raise UnauthorizedError("Invalid authentication token.", code="INVALID_TOKEN")
    user = db.get(User, user_id)
    if user is None or payload.get("tv") != user.token_version:
        raise UnauthorizedError("Your session is no longer valid. Please sign in again.", code="INVALID_TOKEN")
    if not user.is_active:
        raise ForbiddenError("This account has been deactivated.", code="ACCOUNT_DISABLED")
    return user


def get_current_user(
    db: DB, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> User:
    return _user_from_token(db, credentials)


def get_optional_user(
    db: DB, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> User | None:
    if credentials is None:
        return None
    return _user_from_token(db, credentials)


CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def require_roles(*roles: UserRole) -> Callable[[User], User]:
    def dependency(user: CurrentUser) -> User:
        if user.role not in roles:
            raise ForbiddenError("You do not have permission to perform this action.")
        return user

    return dependency


PatientUser = Annotated[User, Depends(require_roles(UserRole.PATIENT))]
StaffOrAdmin = Annotated[User, Depends(require_roles(UserRole.HOSPITAL_STAFF, UserRole.ADMIN))]
AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN))]
