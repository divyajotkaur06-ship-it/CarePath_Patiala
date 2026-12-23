"""Appointment availability (slots) and clinician records.

Slots are application-created: the workbook contains no availability data. Every
state change uses a conditional UPDATE (… WHERE status = expected) and checks the
affected-row count, so concurrent booking/editing cannot interleave unsafely.
Duplicate / overlapping-slot checks run *after* the insert, while this transaction
holds the write lock (SQLite), so two concurrent creators cannot both succeed.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import and_, func, select, update
from sqlalchemy.orm import Session, selectinload

from app.core import clock
from app.core.errors import BadRequestError, ConflictError, NotFoundError, UnprocessableError
from app.core.logging import log_event
from app.models import (
    AppointmentSlot,
    Doctor,
    DoctorSpecialty,
    HospitalSpecialty,
    SlotStatus,
    Specialty,
    User,
)
from app.services.access import ensure_hospital_access

logger = logging.getLogger("app.slots")

MIN_SLOT_MINUTES = 5
MAX_SLOT_MINUTES = 240
MAX_DAYS_AHEAD = 180
MAX_BULK_SLOTS = 200
EDITABLE_STATUSES = (SlotStatus.AVAILABLE, SlotStatus.BLOCKED)


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------


def validate_specialty_for_hospital(db: Session, hospital_id: int, specialty_id: int) -> Specialty:
    specialty = db.get(Specialty, specialty_id)
    if specialty is None or not specialty.is_active:
        raise NotFoundError("Specialty not found.")
    linked = db.scalar(select(HospitalSpecialty.id).where(
        HospitalSpecialty.hospital_id == hospital_id, HospitalSpecialty.specialty_id == specialty_id))
    if linked is None:
        raise UnprocessableError(
            f"{specialty.name} is not listed as a department of this hospital. An administrator can add it.",
            code="SPECIALTY_NOT_AT_HOSPITAL",
        )
    if not specialty.is_bookable:
        raise UnprocessableError(f"{specialty.name} is not a bookable department.", code="SPECIALTY_NOT_BOOKABLE")
    return specialty


def validate_doctor(db: Session, hospital_id: int, specialty_id: int, doctor_id: int) -> Doctor:
    doctor = db.get(Doctor, doctor_id)
    if doctor is None or doctor.hospital_id != hospital_id:
        raise UnprocessableError("Doctor does not belong to this hospital.", code="DOCTOR_NOT_AT_HOSPITAL")
    if not doctor.is_active:
        raise UnprocessableError("Doctor profile is inactive.", code="DOCTOR_INACTIVE")
    has_specialty = db.scalar(select(DoctorSpecialty.id).where(
        DoctorSpecialty.doctor_id == doctor_id, DoctorSpecialty.specialty_id == specialty_id))
    if has_specialty is None:
        raise UnprocessableError("Doctor is not associated with this specialty.", code="DOCTOR_SPECIALTY_MISMATCH")
    return doctor


def validate_times(start_at: datetime, end_at: datetime) -> None:
    if start_at.tzinfo is None or end_at.tzinfo is None:
        raise UnprocessableError("Times must include a timezone offset.", code="NAIVE_DATETIME")
    if start_at >= end_at:
        raise UnprocessableError("Slot start must be before its end.", code="INVALID_TIME_RANGE")
    minutes = (end_at - start_at).total_seconds() / 60
    if not MIN_SLOT_MINUTES <= minutes <= MAX_SLOT_MINUTES:
        raise UnprocessableError(
            f"Slot length must be between {MIN_SLOT_MINUTES} and {MAX_SLOT_MINUTES} minutes.", code="INVALID_DURATION")
    now = clock.now_utc()
    if start_at <= now:
        raise UnprocessableError("Slots cannot be created in the past.", code="SLOT_IN_PAST")
    if start_at > now + timedelta(days=MAX_DAYS_AHEAD):
        raise UnprocessableError(f"Slots can be published at most {MAX_DAYS_AHEAD} days ahead.", code="TOO_FAR_AHEAD")


def _conflict_reason(db: Session, slot: AppointmentSlot) -> str | None:
    """Return a conflict code if another live slot duplicates or (doctor) overlaps this one."""
    live = AppointmentSlot.status != SlotStatus.CANCELLED
    doctor_match = (AppointmentSlot.doctor_id == slot.doctor_id) if slot.doctor_id else AppointmentSlot.doctor_id.is_(None)
    duplicate = db.scalar(select(AppointmentSlot.id).where(
        live, AppointmentSlot.id != slot.id, AppointmentSlot.hospital_id == slot.hospital_id,
        AppointmentSlot.specialty_id == slot.specialty_id, doctor_match,
        AppointmentSlot.start_at == slot.start_at, AppointmentSlot.end_at == slot.end_at,
    ).limit(1))
    if duplicate:
        return "DUPLICATE_SLOT"
    if slot.doctor_id:
        overlap = db.scalar(select(AppointmentSlot.id).where(
            live, AppointmentSlot.id != slot.id, AppointmentSlot.doctor_id == slot.doctor_id,
            AppointmentSlot.start_at < slot.end_at, AppointmentSlot.end_at > slot.start_at,
        ).limit(1))
        if overlap:
            return "DOCTOR_OVERLAP"
    return None


_CONFLICT_MESSAGES = {
    "DUPLICATE_SLOT": "An identical slot already exists for this department and time.",
    "DOCTOR_OVERLAP": "This doctor already has a slot that overlaps this time.",
}


# ---------------------------------------------------------------------------
# Slot creation / editing
# ---------------------------------------------------------------------------


def create_slot(db: Session, user: User, *, hospital_id: int, specialty_id: int, doctor_id: int | None,
                start_at: datetime, end_at: datetime, is_demo: bool = False, note: str | None = None) -> AppointmentSlot:
    ensure_hospital_access(db, user, hospital_id)
    validate_specialty_for_hospital(db, hospital_id, specialty_id)
    if doctor_id is not None:
        validate_doctor(db, hospital_id, specialty_id, doctor_id)
    validate_times(start_at, end_at)
    slot = AppointmentSlot(hospital_id=hospital_id, specialty_id=specialty_id, doctor_id=doctor_id,
                           start_at=start_at, end_at=end_at, status=SlotStatus.AVAILABLE, capacity=1,
                           is_demo=is_demo, note=note, created_by_id=user.id)
    db.add(slot)
    db.flush()  # write lock held from here until commit
    reason = _conflict_reason(db, slot)
    if reason:
        db.rollback()
        raise ConflictError(_CONFLICT_MESSAGES[reason], code=reason)
    db.commit()
    log_event(logger, "slot.created", slot_id=slot.id, hospital_id=hospital_id, specialty_id=specialty_id,
              doctor_id=doctor_id, by_user=user.id, is_demo=is_demo)
    return slot


def bulk_create_slots(db: Session, user: User, *, hospital_id: int, specialty_id: int, doctor_id: int | None,
                      day: date, start_time: time, end_time: time, duration_minutes: int,
                      is_demo: bool = False, note: str | None = None) -> dict:
    """Create consecutive slots on one local date. Existing duplicates/overlaps are skipped and reported."""
    ensure_hospital_access(db, user, hospital_id)
    validate_specialty_for_hospital(db, hospital_id, specialty_id)
    if doctor_id is not None:
        validate_doctor(db, hospital_id, specialty_id, doctor_id)
    if not MIN_SLOT_MINUTES <= duration_minutes <= MAX_SLOT_MINUTES:
        raise UnprocessableError(f"Slot length must be between {MIN_SLOT_MINUTES} and {MAX_SLOT_MINUTES} minutes.",
                                 code="INVALID_DURATION")
    tz = clock.local_tz()
    window_start = datetime.combine(day, start_time, tzinfo=tz)
    window_end = datetime.combine(day, end_time, tzinfo=tz)
    if window_start >= window_end:
        raise UnprocessableError("Start time must be before end time.", code="INVALID_TIME_RANGE")

    candidates: list[tuple[datetime, datetime]] = []
    cursor = window_start
    while cursor + timedelta(minutes=duration_minutes) <= window_end:
        candidates.append((cursor, cursor + timedelta(minutes=duration_minutes)))
        cursor += timedelta(minutes=duration_minutes)
    if not candidates:
        raise UnprocessableError("The time window is shorter than one slot.", code="EMPTY_WINDOW")
    if len(candidates) > MAX_BULK_SLOTS:
        raise UnprocessableError(f"At most {MAX_BULK_SLOTS} slots can be created at once.", code="TOO_MANY_SLOTS")

    skipped: list[dict] = []
    created: list[AppointmentSlot] = []
    for start, end in candidates:
        start_utc, end_utc = start.astimezone(timezone.utc), end.astimezone(timezone.utc)
        try:
            validate_times(start_utc, end_utc)
        except UnprocessableError as exc:
            skipped.append({"start_at": start_utc, "reason": exc.code})
            continue
        slot = AppointmentSlot(hospital_id=hospital_id, specialty_id=specialty_id, doctor_id=doctor_id,
                               start_at=start_utc, end_at=end_utc, status=SlotStatus.AVAILABLE, capacity=1,
                               is_demo=is_demo, note=note, created_by_id=user.id)
        db.add(slot)
        db.flush()
        reason = _conflict_reason(db, slot)
        if reason:
            db.delete(slot)
            db.flush()
            skipped.append({"start_at": start_utc, "reason": reason})
            continue
        created.append(slot)
    db.commit()
    log_event(logger, "slot.bulk_created", hospital_id=hospital_id, specialty_id=specialty_id, doctor_id=doctor_id,
              created=len(created), skipped=len(skipped), by_user=user.id, is_demo=is_demo)
    return {"created": created, "skipped": skipped}


def get_slot_for_staff(db: Session, user: User, slot_id: int) -> AppointmentSlot:
    slot = db.get(AppointmentSlot, slot_id)
    if slot is None:
        raise NotFoundError("Slot not found.")
    ensure_hospital_access(db, user, slot.hospital_id)
    return slot


def update_slot(db: Session, user: User, slot_id: int, *, start_at: datetime | None, end_at: datetime | None,
                doctor_id: int | None, clear_doctor: bool, note: str | None) -> AppointmentSlot:
    slot = get_slot_for_staff(db, user, slot_id)
    new_start = start_at or slot.start_at
    new_end = end_at or slot.end_at
    new_doctor = None if clear_doctor else (doctor_id if doctor_id is not None else slot.doctor_id)
    validate_times(new_start, new_end)
    if new_doctor is not None:
        validate_doctor(db, slot.hospital_id, slot.specialty_id, new_doctor)
    values = {"start_at": new_start, "end_at": new_end, "doctor_id": new_doctor, "updated_at": clock.now_utc()}
    if note is not None:
        values["note"] = note or None
    result = db.execute(
        update(AppointmentSlot)
        .where(AppointmentSlot.id == slot_id, AppointmentSlot.status.in_(EDITABLE_STATUSES),
               AppointmentSlot.start_at > clock.now_utc())
        .values(**values)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        db.rollback()
        raise ConflictError("Only future slots that are not booked can be edited.", code="SLOT_NOT_EDITABLE")
    db.refresh(slot)
    reason = _conflict_reason(db, slot)
    if reason:
        db.rollback()
        raise ConflictError(_CONFLICT_MESSAGES[reason], code=reason)
    db.commit()
    log_event(logger, "slot.updated", slot_id=slot_id, by_user=user.id)
    return slot


_TRANSITIONS = {
    "block": ((SlotStatus.AVAILABLE,), SlotStatus.BLOCKED),
    "unblock": ((SlotStatus.BLOCKED,), SlotStatus.AVAILABLE),
    "cancel": ((SlotStatus.AVAILABLE, SlotStatus.BLOCKED), SlotStatus.CANCELLED),
}


def change_slot_status(db: Session, user: User, slot_id: int, action: str) -> AppointmentSlot:
    if action not in _TRANSITIONS:
        raise BadRequestError("Unknown slot action.")
    slot = get_slot_for_staff(db, user, slot_id)
    allowed_from, target = _TRANSITIONS[action]
    conditions = [AppointmentSlot.id == slot_id, AppointmentSlot.status.in_(allowed_from)]
    if action == "unblock":
        conditions.append(AppointmentSlot.start_at > clock.now_utc())
    result = db.execute(update(AppointmentSlot).where(*conditions)
                        .values(status=target, updated_at=clock.now_utc())
                        .execution_options(synchronize_session=False))
    if result.rowcount != 1:
        db.rollback()
        db.refresh(slot)
        if slot.status == SlotStatus.BOOKED:
            raise ConflictError("This slot is booked. Cancel the appointment first.", code="SLOT_BOOKED")
        raise ConflictError(f"Cannot {action} a slot that is {slot.status.value.lower()}.", code="INVALID_SLOT_TRANSITION")
    db.commit()
    db.refresh(slot)
    log_event(logger, f"slot.{action}", slot_id=slot_id, by_user=user.id)
    return slot


# ---------------------------------------------------------------------------
# Queries
# ---------------------------------------------------------------------------


def _slot_query():
    return select(AppointmentSlot).options(
        selectinload(AppointmentSlot.specialty), selectinload(AppointmentSlot.doctor), selectinload(AppointmentSlot.hospital)
    )


def list_public_slots(db: Session, *, hospital_id: int, specialty_id: int | None = None, doctor_id: int | None = None,
                      date_from: date | None = None, date_to: date | None = None, limit: int = 300) -> list[AppointmentSlot]:
    now = clock.now_utc()
    stmt = _slot_query().where(AppointmentSlot.hospital_id == hospital_id,
                               AppointmentSlot.status == SlotStatus.AVAILABLE, AppointmentSlot.start_at > now)
    if specialty_id is not None:
        stmt = stmt.where(AppointmentSlot.specialty_id == specialty_id)
    if doctor_id is not None:
        stmt = stmt.where(AppointmentSlot.doctor_id == doctor_id)
    if date_from is not None:
        stmt = stmt.where(AppointmentSlot.start_at >= clock.local_day_bounds_utc(date_from)[0])
    if date_to is not None:
        stmt = stmt.where(AppointmentSlot.start_at < clock.local_day_bounds_utc(date_to)[1])
    return list(db.scalars(stmt.order_by(AppointmentSlot.start_at, AppointmentSlot.id).limit(limit)))


def list_staff_slots(db: Session, user: User, *, hospital_id: int, date_from: date | None, date_to: date | None,
                     specialty_id: int | None = None, status: SlotStatus | None = None,
                     limit: int = 500) -> list[AppointmentSlot]:
    ensure_hospital_access(db, user, hospital_id)
    stmt = _slot_query().where(AppointmentSlot.hospital_id == hospital_id)
    if date_from:
        stmt = stmt.where(AppointmentSlot.start_at >= clock.local_day_bounds_utc(date_from)[0])
    if date_to:
        stmt = stmt.where(AppointmentSlot.start_at < clock.local_day_bounds_utc(date_to)[1])
    if specialty_id:
        stmt = stmt.where(AppointmentSlot.specialty_id == specialty_id)
    if status:
        stmt = stmt.where(AppointmentSlot.status == status)
    return list(db.scalars(stmt.order_by(AppointmentSlot.start_at, AppointmentSlot.id).limit(limit)))


# ---------------------------------------------------------------------------
# Doctors (real clinicians entered by authorised staff/admin only)
# ---------------------------------------------------------------------------


def _set_doctor_specialties(db: Session, doctor: Doctor, specialty_ids: list[int]) -> None:
    if not specialty_ids:
        raise UnprocessableError("Select at least one specialty.", code="SPECIALTY_REQUIRED")
    linked = set(db.scalars(select(HospitalSpecialty.specialty_id).where(
        HospitalSpecialty.hospital_id == doctor.hospital_id, HospitalSpecialty.specialty_id.in_(specialty_ids))))
    missing = set(specialty_ids) - linked
    if missing:
        raise UnprocessableError("Every specialty must be a listed department of the hospital.",
                                 code="SPECIALTY_NOT_AT_HOSPITAL", details={"specialty_ids": sorted(missing)})
    current = {link.specialty_id: link for link in doctor.specialty_links}
    for spec_id, link in list(current.items()):
        if spec_id not in specialty_ids:
            doctor.specialty_links.remove(link)
    for spec_id in specialty_ids:
        if spec_id not in current:
            doctor.specialty_links.append(DoctorSpecialty(specialty_id=spec_id))


def create_doctor(db: Session, user: User, *, hospital_id: int, full_name: str, qualification: str | None,
                  registration_number: str | None, specialty_ids: list[int]) -> Doctor:
    ensure_hospital_access(db, user, hospital_id)
    doctor = Doctor(hospital_id=hospital_id, full_name=full_name, qualification=qualification or None,
                    registration_number=registration_number or None, is_active=True, created_by_id=user.id)
    db.add(doctor)
    db.flush()
    _set_doctor_specialties(db, doctor, specialty_ids)
    db.commit()
    log_event(logger, "doctor.created", doctor_id=doctor.id, hospital_id=hospital_id, by_user=user.id)
    return load_doctor(db, doctor.id)


def load_doctor(db: Session, doctor_id: int) -> Doctor:
    doctor = db.scalar(select(Doctor).where(Doctor.id == doctor_id)
                       .options(selectinload(Doctor.specialty_links).selectinload(DoctorSpecialty.specialty)))
    if doctor is None:
        raise NotFoundError("Doctor not found.")
    return doctor


def update_doctor(db: Session, user: User, doctor_id: int, *, full_name: str | None, qualification: str | None,
                  registration_number: str | None, specialty_ids: list[int] | None, is_active: bool | None) -> dict:
    doctor = load_doctor(db, doctor_id)
    ensure_hospital_access(db, user, doctor.hospital_id)
    if full_name is not None:
        doctor.full_name = full_name
    if qualification is not None:
        doctor.qualification = qualification or None
    if registration_number is not None:
        doctor.registration_number = registration_number or None
    if specialty_ids is not None:
        _set_doctor_specialties(db, doctor, specialty_ids)
    blocked = 0
    if is_active is not None and is_active != doctor.is_active:
        doctor.is_active = is_active
        if not is_active:
            # Stop new bookings with an inactive clinician; existing bookings are left for staff to handle.
            result = db.execute(update(AppointmentSlot)
                                .where(AppointmentSlot.doctor_id == doctor.id, AppointmentSlot.status == SlotStatus.AVAILABLE,
                                       AppointmentSlot.start_at > clock.now_utc())
                                .values(status=SlotStatus.BLOCKED, updated_at=clock.now_utc())
                                .execution_options(synchronize_session=False))
            blocked = result.rowcount
    db.commit()
    log_event(logger, "doctor.updated", doctor_id=doctor.id, by_user=user.id, active=doctor.is_active, blocked_slots=blocked)
    return {"doctor": load_doctor(db, doctor.id), "blocked_future_slots": blocked}


def list_doctors(db: Session, hospital_id: int, include_inactive: bool = False) -> list[Doctor]:
    stmt = (select(Doctor).where(Doctor.hospital_id == hospital_id)
            .options(selectinload(Doctor.specialty_links).selectinload(DoctorSpecialty.specialty))
            .order_by(Doctor.is_active.desc(), func.lower(Doctor.full_name)))
    if not include_inactive:
        stmt = stmt.where(Doctor.is_active.is_(True))
    return list(db.scalars(stmt))


def slot_counts_by_status(db: Session, hospital_id: int, start: datetime, end: datetime) -> dict[str, int]:
    rows = db.execute(select(AppointmentSlot.status, func.count()).where(
        and_(AppointmentSlot.hospital_id == hospital_id, AppointmentSlot.start_at >= start, AppointmentSlot.start_at < end)
    ).group_by(AppointmentSlot.status))
    counts = {s.value: 0 for s in SlotStatus}
    for status, count in rows:
        counts[status.value] = count
    return counts
