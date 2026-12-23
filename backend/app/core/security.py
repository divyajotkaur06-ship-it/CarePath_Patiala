"""Password hashing (Argon2 via pwdlib) and JWT access tokens (PyJWT)."""

from __future__ import annotations

from datetime import timedelta

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core import clock
from app.core.config import get_settings

_password_hash = PasswordHash((Argon2Hasher(),))


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hash.verify(password, password_hash)
    except Exception:  # malformed hash etc. -> treat as mismatch
        return False


# Used to keep login timing similar whether or not the email exists.
DUMMY_PASSWORD_HASH = hash_password("timing-equaliser-not-a-real-account")


def create_access_token(*, user_id: int, role: str, token_version: int) -> tuple[str, int]:
    settings = get_settings()
    now = clock.now_utc()
    expires_in = settings.access_token_expiry_minutes * 60
    payload = {
        "sub": str(user_id),
        "role": role,
        "tv": token_version,
        "typ": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=expires_in)).timestamp()),
    }
    token = jwt.encode(payload, settings.resolved_jwt_secret(), algorithm=settings.jwt_algorithm)
    return token, expires_in


def decode_access_token(token: str) -> dict:
    """Raise jwt.PyJWTError subclasses on any problem (bad signature, expired, malformed)."""
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.resolved_jwt_secret(),
        algorithms=[settings.jwt_algorithm],
        # Time claims are checked below against the application clock (see app.core.clock)
        # so that behaviour is identical in production and in frozen-time tests.
        options={"require": ["sub", "exp", "iat"], "verify_exp": False, "verify_iat": False},
    )
    if payload.get("typ") != "access":
        raise jwt.InvalidTokenError("wrong token type")
    now = int(clock.now_utc().timestamp())
    if not isinstance(payload["exp"], int) or payload["exp"] <= now:
        raise jwt.ExpiredSignatureError("expired")
    if not isinstance(payload["iat"], int) or payload["iat"] > now + 60:
        raise jwt.ImmatureSignatureError("issued in the future")
    return payload
