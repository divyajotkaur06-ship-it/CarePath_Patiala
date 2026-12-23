"""Administration: real metrics, hospital directory edits, specialties, staff accounts, import audit."""

from __future__ import annotations

import json
import logging
import re

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core import clock
from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.core.logging import log_event
from app.core.security import hash_password
from app.models import (
    Appointment,
    AppointmentSlot,
    Doctor,
    Hospital,
    HospitalCategory,
    HospitalSpecialty,
    ImportRun,
    LinkSource,
    SlotStatus,
    Specialty,
    SpecialtySource,
    StaffHospitalAssignment,
    User,
    UserRole,
)

logger = logging.getLogger("app.admin")


def overview(db: Session) -> dict:
    now = clock.now_utc()
    today_start, today_end = clock.local_day_bounds_utc(clock.local_today())
    active_h = Hospital.is_active.is_(True)
    categories = {c.value: 0 for c in HospitalCategory}
    for cat, count in db.execute(select(Hospital.category, func.count()).where(active_h).group_by(Hospital.category)):
        categories[cat.value] = count
    roles = {r.value: 0 for r in UserRole}
    for role, count in db.execute(select(User.role, func.count()).where(User.is_active.is_(True)).group_by(User.role)):
        roles[role.value] = count
    latest = db.scalar(select(ImportRun).order_by(ImportRun.id.desc()).limit(1))
    return {
        "hospitals_total": sum(categories.values()),
        "hospitals_inactive": db.scalar(select(func.count()).select_from(Hospital).where(Hospital.is_active.is_(False))) or 0,
        "hospitals_by_category": categories,
        "hospitals_with_source_url": db.scalar(select(func.count()).select_from(Hospital)
                                               .where(active_h, Hospital.verification_source_url.is_not(None))) or 0,
        "specialties_total": db.scalar(select(func.count()).select_from(Specialty).where(Specialty.is_active.is_(True))) or 0,
        "specialties_linked": db.scalar(select(func.count(func.distinct(HospitalSpecialty.specialty_id)))) or 0,
        "users_by_role": roles,
        "doctors_active": db.scalar(select(func.count()).select_from(Doctor).where(Doctor.is_active.is_(True))) or 0,
        "open_future_slots": db.scalar(select(func.count()).select_from(AppointmentSlot).where(
            AppointmentSlot.status == SlotStatus.AVAILABLE, AppointmentSlot.start_at > now)) or 0,
        "appointments_today": db.scalar(select(func.count()).select_from(Appointment)
                                        .join(AppointmentSlot, Appointment.slot_id == AppointmentSlot.id)
                                        .where(AppointmentSlot.start_at >= today_start,
                                               AppointmentSlot.start_at < today_end)) or 0,
        "latest_import": import_run_brief(latest) if latest else None,
    }


# ---------------------------------------------------------------------------
# Hospitals
# ---------------------------------------------------------------------------


EDITABLE_HOSPITAL_FIELDS = ("name", "category", "address", "locality", "pincode", "telephone",
                            "verification_source_url", "is_active")


def update_hospital(db: Session, admin: User, hospital_id: int, changes: dict) -> Hospital:
    hospital = db.get(Hospital, hospital_id)
    if hospital is None:
        raise NotFoundError("Hospital not found.")
    url = changes.get("verification_source_url")
    if url and not re.match(r"^https?://[^\s/]+\.[^\s]+$", url):
        raise UnprocessableError("Source URL must be a full http(s) address.", code="INVALID_URL")
    applied = []
    for key in EDITABLE_HOSPITAL_FIELDS:
        if key in changes:
            value = changes[key]
            if isinstance(value, str):
                value = value.strip() or None
            if key == "name" and not value:
                raise UnprocessableError("Name cannot be empty.")
            if getattr(hospital, key) != value:
                setattr(hospital, key, value)
                applied.append(key)
    if applied:
        hospital.manually_edited_at = clock.now_utc()
    db.commit()
    log_event(logger, "admin.hospital_updated", hospital_id=hospital.id, fields=applied, by_user=admin.id)
    return hospital


def add_hospital_specialty(db: Session, admin: User, hospital_id: int, specialty_id: int) -> None:
    if db.get(Hospital, hospital_id) is None:
        raise NotFoundError("Hospital not found.")
    if db.get(Specialty, specialty_id) is None:
        raise NotFoundError("Specialty not found.")
    exists = db.scalar(select(HospitalSpecialty.id).where(HospitalSpecialty.hospital_id == hospital_id,
                                                          HospitalSpecialty.specialty_id == specialty_id))
    if exists:
        raise ConflictError("This department is already linked.", code="ALREADY_LINKED")
    db.add(HospitalSpecialty(hospital_id=hospital_id, specialty_id=specialty_id, source=LinkSource.ADMIN,
                             source_terms=None))
    hospital = db.get(Hospital, hospital_id)
    hospital.manually_edited_at = clock.now_utc()
    db.commit()
    log_event(logger, "admin.hospital_specialty_added", hospital_id=hospital_id, specialty_id=specialty_id, by_user=admin.id)


def remove_hospital_specialty(db: Session, admin: User, hospital_id: int, specialty_id: int) -> None:
    link = db.scalar(select(HospitalSpecialty).where(HospitalSpecialty.hospital_id == hospital_id,
                                                     HospitalSpecialty.specialty_id == specialty_id))
    if link is None:
        raise NotFoundError("Department link not found.")
    future = db.scalar(select(func.count()).select_from(AppointmentSlot).where(
        AppointmentSlot.hospital_id == hospital_id, AppointmentSlot.specialty_id == specialty_id,
        AppointmentSlot.status.in_((SlotStatus.AVAILABLE, SlotStatus.BOOKED)), AppointmentSlot.start_at > clock.now_utc()))
    if future:
        raise ConflictError("This department has future slots. Cancel or block them first.", code="HAS_FUTURE_SLOTS")
    db.delete(link)
    db.get(Hospital, hospital_id).manually_edited_at = clock.now_utc()
    db.commit()
    log_event(logger, "admin.hospital_specialty_removed", hospital_id=hospital_id, specialty_id=specialty_id, by_user=admin.id)


# ---------------------------------------------------------------------------
# Specialties
# ---------------------------------------------------------------------------


def list_specialties(db: Session, include_inactive: bool = False, bookable_only: bool = False) -> list[dict]:
    counts = dict(db.execute(
        select(HospitalSpecialty.specialty_id, func.count(HospitalSpecialty.id))
        .join(Hospital, Hospital.id == HospitalSpecialty.hospital_id)
        .where(Hospital.is_active.is_(True)).group_by(HospitalSpecialty.specialty_id)
    ).all())
    stmt = select(Specialty).order_by(Specialty.name)
    if not include_inactive:
        stmt = stmt.where(Specialty.is_active.is_(True))
    if bookable_only:
        stmt = stmt.where(Specialty.is_bookable.is_(True))
    return [
        {"id": s.id, "slug": s.slug, "name": s.name, "description": s.description, "body_system": s.body_system,
         "is_bookable": s.is_bookable, "is_active": s.is_active, "source": s.source.value,
         "hospital_count": counts.get(s.id, 0)}
        for s in db.scalars(stmt)
    ]


def create_specialty(db: Session, admin: User, name: str, description: str | None, is_bookable: bool) -> Specialty:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not slug:
        raise UnprocessableError("Invalid specialty name.")
    if db.scalar(select(Specialty.id).where(or_(Specialty.slug == slug, func.lower(Specialty.name) == name.lower()))):
        raise ConflictError("A specialty with this name already exists.", code="SPECIALTY_EXISTS")
    spec = Specialty(slug=slug, name=name, description=description, is_bookable=is_bookable, is_active=True,
                     source=SpecialtySource.ADMIN, body_system=None)
    db.add(spec)
    db.commit()
    log_event(logger, "admin.specialty_created", specialty_id=spec.id, by_user=admin.id)
    return spec


def update_specialty(db: Session, admin: User, specialty_id: int, changes: dict) -> Specialty:
    spec = db.get(Specialty, specialty_id)
    if spec is None:
        raise NotFoundError("Specialty not found.")
    for key in ("description", "is_bookable", "is_active"):
        if key in changes and changes[key] is not None:
            setattr(spec, key, changes[key])
    db.commit()
    log_event(logger, "admin.specialty_updated", specialty_id=spec.id, by_user=admin.id)
    return spec


# ---------------------------------------------------------------------------
# Users (staff/admin accounts; minimum patient data exposed)
# ---------------------------------------------------------------------------


def user_out(db: Session, user: User) -> dict:
    hospitals = []
    if user.role == UserRole.HOSPITAL_STAFF:
        hospitals = [{"id": a.hospital.id, "name": a.hospital.name}
                     for a in sorted(user.hospital_assignments, key=lambda a: a.hospital.name)]
    return {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role.value,
            "is_active": user.is_active, "created_at": user.created_at, "hospitals": hospitals}


def list_users(db: Session, role: UserRole | None, q: str | None, page: int, page_size: int) -> tuple[list[dict], int]:
    stmt = select(User).options(selectinload(User.hospital_assignments).selectinload(StaffHospitalAssignment.hospital))
    if role:
        stmt = stmt.where(User.role == role)
    if q:
        pattern = f"%{q.strip().lower()}%"
        stmt = stmt.where(or_(func.lower(User.email).like(pattern), func.lower(User.full_name).like(pattern)))
    total = db.scalar(select(func.count()).select_from(stmt.with_only_columns(User.id).order_by(None).subquery())) or 0
    users = db.scalars(stmt.order_by(User.role, func.lower(User.full_name)).offset((page - 1) * page_size).limit(page_size))
    return [user_out(db, u) for u in users], total


def _set_assignments(db: Session, user: User, hospital_ids: list[int]) -> None:
    found = set(db.scalars(select(Hospital.id).where(Hospital.id.in_(hospital_ids))))
    missing = set(hospital_ids) - found
    if missing:
        raise UnprocessableError("Unknown hospital id(s).", details={"hospital_ids": sorted(missing)})
    current = {a.hospital_id: a for a in user.hospital_assignments}
    for hid, assignment in list(current.items()):
        if hid not in hospital_ids:
            user.hospital_assignments.remove(assignment)
    for hid in hospital_ids:
        if hid not in current:
            user.hospital_assignments.append(StaffHospitalAssignment(hospital_id=hid))


def create_user(db: Session, admin: User, *, email: str, full_name: str, password: str, role: UserRole,
                hospital_ids: list[int]) -> User:
    if role == UserRole.PATIENT:
        raise UnprocessableError("Patients register themselves; create staff or admin accounts here.")
    if db.scalar(select(User.id).where(User.email == email)):
        raise ConflictError("An account with this email already exists.", code="EMAIL_TAKEN")
    user = User(email=email, full_name=full_name, password_hash=hash_password(password), role=role, is_active=True)
    db.add(user)
    db.flush()
    if role == UserRole.HOSPITAL_STAFF:
        if not hospital_ids:
            raise UnprocessableError("Assign at least one hospital to a staff account.", code="HOSPITAL_REQUIRED")
        _set_assignments(db, user, hospital_ids)
    db.commit()
    log_event(logger, "admin.user_created", user_id=user.id, role=role.value, by_user=admin.id)
    return load_user(db, user.id)


def load_user(db: Session, user_id: int) -> User:
    user = db.scalar(select(User).where(User.id == user_id)
                     .options(selectinload(User.hospital_assignments).selectinload(StaffHospitalAssignment.hospital)))
    if user is None:
        raise NotFoundError("User not found.")
    return user


def update_user(db: Session, admin: User, user_id: int, *, is_active: bool | None, hospital_ids: list[int] | None,
                full_name: str | None) -> User:
    user = load_user(db, user_id)
    if user.id == admin.id and is_active is False:
        raise UnprocessableError("You cannot deactivate your own account.")
    revoke = False
    if full_name:
        user.full_name = full_name
    if is_active is not None and is_active != user.is_active:
        user.is_active = is_active
        revoke = not is_active
    if hospital_ids is not None:
        if user.role != UserRole.HOSPITAL_STAFF:
            raise UnprocessableError("Only staff accounts have hospital assignments.")
        _set_assignments(db, user, hospital_ids)
    if revoke:
        user.token_version += 1
    db.commit()
    log_event(logger, "admin.user_updated", user_id=user.id, by_user=admin.id, active=user.is_active)
    return load_user(db, user.id)


# ---------------------------------------------------------------------------
# Import audit
# ---------------------------------------------------------------------------


def import_run_brief(run: ImportRun) -> dict:
    return {"id": run.id, "status": run.status.value, "started_at": run.started_at, "finished_at": run.finished_at,
            "source_file": run.source_file.replace("\\", "/").split("/")[-1], "source_sha256": run.source_sha256,
            "sheet_name": run.sheet_name, "triggered_by": run.triggered_by,
            "summary": json.loads(run.summary_json) if run.summary_json else None}


def import_run_detail(db: Session, run_id: int) -> dict:
    run = db.scalar(select(ImportRun).where(ImportRun.id == run_id).options(selectinload(ImportRun.warnings)))
    if run is None:
        raise NotFoundError("Import run not found.")
    brief = import_run_brief(run)
    brief["warnings"] = [
        {"severity": w.severity, "code": w.code, "source_row": w.source_row, "field": w.field,
         "message": w.message, "raw_value": w.raw_value}
        for w in run.warnings
    ]
    return brief
