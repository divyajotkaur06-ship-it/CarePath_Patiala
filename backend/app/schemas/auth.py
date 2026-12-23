from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.models import UserRole
from app.schemas.common import Email, ORMModel, PersonName, Phone


class RegisterRequest(BaseModel):
    full_name: PersonName
    email: Email
    password: str = Field(min_length=8, max_length=128)
    phone: Phone = None


class LoginRequest(BaseModel):
    email: Email
    password: str = Field(min_length=1, max_length=128)


class AssignedHospital(ORMModel):
    id: int
    name: str


class UserOut(ORMModel):
    id: int
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime


class MeOut(UserOut):
    phone: str | None = None
    hospitals: list[AssignedHospital] = []


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: MeOut


class ProfileUpdate(BaseModel):
    full_name: PersonName | None = None
    phone: Phone = None


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
