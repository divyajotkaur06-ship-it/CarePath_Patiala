"""Hospital-scoped authorisation. Enforced server-side for every operational action."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, NotFoundError
from app.models import Hospital, StaffHospitalAssignment, User, UserRole


def staff_hospital_ids(db: Session, user: User) -> set[int]:
    return set(db.scalars(select(StaffHospitalAssignment.hospital_id).where(StaffHospitalAssignment.user_id == user.id)))


def ensure_hospital_access(db: Session, user: User, hospital_id: int) -> Hospital:
    """Admins may manage any hospital; staff only hospitals they are assigned to."""
    hospital = db.get(Hospital, hospital_id)
    if hospital is None:
        raise NotFoundError("Hospital not found.")
    if user.role == UserRole.ADMIN:
        return hospital
    if user.role == UserRole.HOSPITAL_STAFF and hospital_id in staff_hospital_ids(db, user):
        return hospital
    raise ForbiddenError("You are not authorised to manage this hospital.", code="HOSPITAL_ACCESS_DENIED")
