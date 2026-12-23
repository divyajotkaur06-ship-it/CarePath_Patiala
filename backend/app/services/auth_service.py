from __future__ import annotations

import hashlib
import logging

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, ForbiddenError, UnauthorizedError
from app.core.logging import log_event
from app.core.security import DUMMY_PASSWORD_HASH, create_access_token, hash_password, verify_password
from app.models import PatientProfile, User, UserRole
from app.schemas.auth import MeOut, RegisterRequest, TokenResponse
from app.services.access import staff_hospital_ids
from app.models import Hospital

logger = logging.getLogger("app.auth")


def _email_fingerprint(email: str) -> str:
    """Short non-reversible fingerprint so failed logins can be correlated without logging the address."""
    return hashlib.sha256(email.encode("utf-8")).hexdigest()[:12]


def me_payload(db: Session, user: User) -> MeOut:
    hospitals = []
    if user.role == UserRole.HOSPITAL_STAFF:
        ids = staff_hospital_ids(db, user)
        if ids:
            hospitals = [{"id": h.id, "name": h.name} for h in db.scalars(select(Hospital).where(Hospital.id.in_(ids)).order_by(Hospital.name))]
    phone = user.patient_profile.phone if user.patient_profile else None
    return MeOut(id=user.id, email=user.email, full_name=user.full_name, role=user.role, is_active=user.is_active,
                 created_at=user.created_at, phone=phone, hospitals=hospitals)


def register_patient(db: Session, data: RegisterRequest) -> User:
    if db.scalar(select(User.id).where(User.email == data.email)) is not None:
        raise ConflictError("An account with this email already exists.", code="EMAIL_TAKEN")
    user = User(email=data.email, full_name=data.full_name, password_hash=hash_password(data.password),
                role=UserRole.PATIENT, is_active=True)
    user.patient_profile = PatientProfile(phone=data.phone)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConflictError("An account with this email already exists.", code="EMAIL_TAKEN")
    log_event(logger, "auth.registered", user_id=user.id, role=user.role.value)
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        verify_password(password, DUMMY_PASSWORD_HASH)  # equalise timing
        log_event(logger, "auth.login_failed", logging.WARNING, reason="unknown_email", email_fp=_email_fingerprint(email))
        raise UnauthorizedError("Invalid email or password.", code="INVALID_CREDENTIALS")
    if not verify_password(password, user.password_hash):
        log_event(logger, "auth.login_failed", logging.WARNING, reason="bad_password", user_id=user.id)
        raise UnauthorizedError("Invalid email or password.", code="INVALID_CREDENTIALS")
    if not user.is_active:
        log_event(logger, "auth.login_failed", logging.WARNING, reason="inactive", user_id=user.id)
        raise ForbiddenError("This account has been deactivated.", code="ACCOUNT_DISABLED")
    log_event(logger, "auth.login_succeeded", user_id=user.id, role=user.role.value)
    return user


def issue_token(db: Session, user: User) -> TokenResponse:
    token, expires_in = create_access_token(user_id=user.id, role=user.role.value, token_version=user.token_version)
    return TokenResponse(access_token=token, expires_in=expires_in, user=me_payload(db, user))


def revoke_tokens(db: Session, user: User) -> None:
    """Invalidate every token issued to this user (used by logout, deactivation, role change)."""
    user.token_version += 1
    db.commit()
