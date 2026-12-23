from __future__ import annotations

from fastapi import APIRouter, Response, status

from app.api.deps import DB, CurrentUser
from app.core.errors import UnauthorizedError
from app.core.security import hash_password, verify_password
from app.models import PatientProfile, UserRole
from app.schemas.auth import LoginRequest, MeOut, PasswordChange, ProfileUpdate, RegisterRequest, TokenResponse
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, db: DB) -> TokenResponse:
    """Register a PATIENT account and return an access token."""
    user = auth_service.register_patient(db, body)
    return auth_service.issue_token(db, user)


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: DB) -> TokenResponse:
    user = auth_service.authenticate(db, body.email, body.password)
    return auth_service.issue_token(db, user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(user: CurrentUser, db: DB) -> Response:
    """Revoke all tokens for this account (JWTs carry a token version)."""
    auth_service.revoke_tokens(db, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=MeOut)
def me(user: CurrentUser, db: DB) -> MeOut:
    return auth_service.me_payload(db, user)


@router.patch("/me", response_model=MeOut)
def update_me(body: ProfileUpdate, user: CurrentUser, db: DB) -> MeOut:
    if body.full_name:
        user.full_name = body.full_name
    if "phone" in body.model_fields_set and user.role == UserRole.PATIENT:
        if user.patient_profile is None:
            user.patient_profile = PatientProfile(phone=body.phone)
        else:
            user.patient_profile.phone = body.phone
    db.commit()
    return auth_service.me_payload(db, user)


@router.post("/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(body: PasswordChange, user: CurrentUser, db: DB) -> Response:
    if not verify_password(body.current_password, user.password_hash):
        raise UnauthorizedError("Current password is incorrect.", code="INVALID_CREDENTIALS")
    user.password_hash = hash_password(body.new_password)
    user.token_version += 1  # sign out other sessions
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
