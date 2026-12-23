"""Appointment booking and cancellation.

Double-booking prevention (never "SELECT then INSERT"):

    UPDATE appointment_slots SET status='BOOKED'
     WHERE id=:slot AND status='AVAILABLE' AND start_at > :now

Only if exactly one row changed is the appointment inserted, in the same short
transaction. A second concurrent request finds status='BOOKED' and gets HTTP 409.
The partial unique index uq_appointments_active_slot (one non-cancelled appointment
per slot) is a second, database-level guard.
"""

from __future__ import annotations

import logging
import secrets
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core import clock
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.logging import log_event
from app.models import (
    ACTIVE_APPOINTMENT_STATUSES,
    Appointment,
    AppointmentSlot,
    AppointmentStatus,
    SlotStatus,
    User,
    UserRole,
)
from app.services.access import staff_hospital_ids

logger = logging.getLogger("app.booking")

_REF_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I confusion

CANCELLATION_POLICY = (
    "You can cancel online at any time before the appointment start time. A cancelled slot is released so "
    "another patient can book it. After the start time, please contact the hospital directly."
)

# How long after the slot ends a patient may still check in on the appointment day.
CHECK_IN_GRACE_MINUTES = 60


def _new_reference(db: Session) -> str:
    for _ in range(10):
        ref = "CP-" + "".join(secrets.choice(_REF_ALPHABET) for _ in range(6))
        if db.scalar(select(Appointment.id).where(Appointment.booking_reference == ref)) is None:
            return ref
    raise RuntimeError("could not allocate booking reference")  # pragma: no cover


def appointment_query():
    return select(Appointment).options(
        selectinload(Appointment.slot),
        selectinload(Appointment.hospital),
        selectinload(Appointment.specialty),
        selectinload(Appointment.doctor),
        selectinload(Appointment.token),
        selectinload(Appointment.patient),
    )


def load_appointment(db: Session, appointment_id: int) -> Appointment:
    appt = db.scalar(appointment_query().where(Appointment.id == appointment_id))
    if appt is None:
        raise NotFoundError("Appointment not found.")
    return appt


def book_slot(db: Session, patient: User, slot_id: int) -> Appointment:
    slot = db.get(AppointmentSlot, slot_id)
    if slot is None:
        raise NotFoundError("Appointment slot not found.", code="SLOT_NOT_FOUND")

    # Business rule: a patient cannot hold two active appointments at overlapping times.
    clash = db.scalar(
        select(Appointment.id).join(AppointmentSlot, Appointment.slot_id == AppointmentSlot.id).where(
            Appointment.patient_id == patient.id,
            Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
            AppointmentSlot.start_at < slot.end_at,
            AppointmentSlot.end_at > slot.start_at,
        ).limit(1)
    )
    if clash is not None:
        raise ConflictError("You already have an appointment at an overlapping time.", code="PATIENT_TIME_CONFLICT")

    now = clock.now_utc()
    claimed = db.execute(
        update(AppointmentSlot)
        .where(AppointmentSlot.id == slot_id, AppointmentSlot.status == SlotStatus.AVAILABLE,
               AppointmentSlot.start_at > now)
        .values(status=SlotStatus.BOOKED, updated_at=now)
        .execution_options(synchronize_session=False)
    )
    if claimed.rowcount != 1:
        db.rollback()
        db.refresh(slot)
        if slot.status == SlotStatus.BOOKED:
            raise ConflictError("Sorry, this slot has just been booked by someone else. Please choose another time.",
                                code="SLOT_ALREADY_BOOKED")
        if slot.status in (SlotStatus.BLOCKED, SlotStatus.CANCELLED):
            raise ConflictError("This slot is no longer available for booking.", code="SLOT_UNAVAILABLE")
        raise ConflictError("This slot has already started and can no longer be booked.", code="SLOT_IN_PAST")

    # We now hold the slot. Re-read it inside the transaction for current hospital/specialty/doctor.
    db.refresh(slot)
    appointment = Appointment(
        booking_reference=_new_reference(db),
        patient_id=patient.id,
        slot_id=slot.id,
        hospital_id=slot.hospital_id,
        specialty_id=slot.specialty_id,
        doctor_id=slot.doctor_id,
        status=AppointmentStatus.BOOKED,
    )
    db.add(appointment)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConflictError("This slot has just been booked by someone else. Please choose another time.",
                            code="SLOT_ALREADY_BOOKED")
    log_event(logger, "appointment.booked", appointment_id=appointment.id, slot_id=slot.id,
              hospital_id=slot.hospital_id, patient_id=patient.id, is_demo=slot.is_demo)
    return load_appointment(db, appointment.id)


def ensure_can_view(db: Session, user: User, appt: Appointment) -> None:
    if user.role == UserRole.ADMIN:
        return
    if user.role == UserRole.PATIENT and appt.patient_id == user.id:
        return
    if user.role == UserRole.HOSPITAL_STAFF and appt.hospital_id in staff_hospital_ids(db, user):
        return
    raise ForbiddenError("You do not have access to this appointment.")


def get_appointment(db: Session, user: User, appointment_id: int) -> Appointment:
    appt = load_appointment(db, appointment_id)
    ensure_can_view(db, user, appt)
    return appt


def cancel_appointment(db: Session, user: User, appointment_id: int, reason: str | None = None,
                       release_slot: bool | None = None) -> Appointment:
    """Patients cancel their own BOOKED appointment before it starts (slot is released).

    Staff/admin may cancel for their hospital; by default the slot is then BLOCKED
    (hospital-initiated cancellations usually mean the time is no longer offered)
    unless release_slot=True.
    """
    appt = load_appointment(db, appointment_id)
    ensure_can_view(db, user, appt)
    now = clock.now_utc()
    is_patient = user.role == UserRole.PATIENT
    if appt.status != AppointmentStatus.BOOKED:
        raise ConflictError(f"Only booked appointments can be cancelled (current status: {appt.status.value}).",
                            code="NOT_CANCELLABLE")
    if is_patient and appt.slot.start_at <= now:
        raise ConflictError("This appointment has already started. Please contact the hospital.", code="TOO_LATE_TO_CANCEL")

    changed = db.execute(
        update(Appointment)
        .where(Appointment.id == appt.id, Appointment.status == AppointmentStatus.BOOKED)
        .values(status=AppointmentStatus.CANCELLED, cancelled_at=now, cancelled_by_id=user.id,
                cancellation_reason=(reason or None), updated_at=now)
        .execution_options(synchronize_session=False)
    )
    if changed.rowcount != 1:
        db.rollback()
        raise ConflictError("The appointment status changed. Please refresh.", code="NOT_CANCELLABLE")

    release = release_slot if release_slot is not None else is_patient
    slot_future = appt.slot.start_at > now
    new_slot_status = SlotStatus.AVAILABLE if (release and slot_future) else SlotStatus.BLOCKED
    db.execute(
        update(AppointmentSlot)
        .where(AppointmentSlot.id == appt.slot_id, AppointmentSlot.status == SlotStatus.BOOKED)
        .values(status=new_slot_status, updated_at=now)
        .execution_options(synchronize_session=False)
    )
    db.commit()
    log_event(logger, "appointment.cancelled", appointment_id=appt.id, by_user=user.id, by_role=user.role.value,
              slot_released=new_slot_status == SlotStatus.AVAILABLE)
    db.expire_all()
    return load_appointment(db, appt.id)


def list_patient_appointments(db: Session, patient: User, scope: str = "all") -> list[Appointment]:
    now = clock.now_utc()
    stmt = appointment_query().join(AppointmentSlot, Appointment.slot_id == AppointmentSlot.id).where(
        Appointment.patient_id == patient.id)
    if scope == "upcoming":
        stmt = stmt.where(Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
                          AppointmentSlot.end_at > now - _grace()).order_by(AppointmentSlot.start_at)
    elif scope == "past":
        stmt = stmt.where(~(Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES) & (AppointmentSlot.end_at > now - _grace())))
        stmt = stmt.order_by(AppointmentSlot.start_at.desc())
    else:
        stmt = stmt.order_by(AppointmentSlot.start_at.desc())
    return list(db.scalars(stmt))


def _grace() -> timedelta:
    return timedelta(minutes=CHECK_IN_GRACE_MINUTES)


def appointment_flags(appt: Appointment, now: datetime | None = None) -> dict:
    """Derived, UI-facing permissions for an appointment (computed server-side)."""
    now = now or clock.now_utc()
    local_day = clock.to_local(appt.slot.start_at).date()
    today = clock.to_local(now).date()
    check_in_open = (
        appt.status == AppointmentStatus.BOOKED
        and local_day == today
        and now <= appt.slot.end_at + _grace()
    )
    return {
        "can_cancel": appt.status == AppointmentStatus.BOOKED and appt.slot.start_at > now,
        "can_check_in": check_in_open,
        "check_in_date": local_day,
        "check_in_state": (
            "CHECKED_IN" if appt.token is not None
            else "OPEN" if check_in_open
            else "NOT_YET" if appt.status == AppointmentStatus.BOOKED and local_day > today
            else "CLOSED"
        ),
    }
