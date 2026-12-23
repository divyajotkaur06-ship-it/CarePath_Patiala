"""Same-day check-in, digital tokens and queue management.

* Tokens are issued at CHECK-IN on the appointment day, never at booking time.
* Queue scope: hospital + specialty + local calendar date (+ doctor when the slot
  names one).
* Token numbers come from an atomic counter:
      UPDATE queue_days SET last_token_number = last_token_number + 1
       WHERE id = :q RETURNING last_token_number
  plus a UNIQUE(queue_id, token_number) constraint, so two simultaneous check-ins
  can never receive the same number.
* Queue position is shown; waiting time is NOT predicted (no historical data).
"""

from __future__ import annotations

import logging
from datetime import date

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from app.core import clock
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.logging import log_event
from app.models import (
    Appointment,
    AppointmentSlot,
    AppointmentStatus,
    QueueDay,
    QueueToken,
    TokenStatus,
    User,
    UserRole,
)
from app.services.access import ensure_hospital_access
from app.services.booking_service import appointment_flags, appointment_query, ensure_can_view, load_appointment

logger = logging.getLogger("app.queue")


def scope_key(hospital_id: int, specialty_id: int, doctor_id: int | None, day: date) -> str:
    return f"{hospital_id}:{specialty_id}:{doctor_id or 0}:{day.isoformat()}"


def _get_or_create_queue(db: Session, hospital_id: int, specialty_id: int, doctor_id: int | None, day: date) -> QueueDay:
    key = scope_key(hospital_id, specialty_id, doctor_id, day)
    values = dict(scope_key=key, hospital_id=hospital_id, specialty_id=specialty_id, doctor_id=doctor_id,
                  service_date=day, last_token_number=0, created_at=clock.now_utc())
    dialect = db.get_bind().dialect.name
    if dialect in ("sqlite", "postgresql"):
        if dialect == "sqlite":
            from sqlalchemy.dialects.sqlite import insert
        else:
            from sqlalchemy.dialects.postgresql import insert
        db.execute(insert(QueueDay).values(**values).on_conflict_do_nothing(index_elements=["scope_key"]))
    else:  # pragma: no cover - other databases
        if db.scalar(select(QueueDay.id).where(QueueDay.scope_key == key)) is None:
            db.add(QueueDay(**values))
            db.flush()
    queue = db.scalar(select(QueueDay).where(QueueDay.scope_key == key))
    assert queue is not None
    return queue


def check_in(db: Session, actor: User, appointment_id: int) -> QueueToken:
    appt = load_appointment(db, appointment_id)
    ensure_can_view(db, actor, appt)
    now = clock.now_utc()
    if appt.token is not None or appt.status in (AppointmentStatus.CHECKED_IN, AppointmentStatus.IN_CONSULTATION):
        raise ConflictError("This appointment is already checked in.", code="ALREADY_CHECKED_IN")
    if appt.status != AppointmentStatus.BOOKED:
        raise ConflictError(f"Cannot check in an appointment that is {appt.status.value.lower().replace('_', ' ')}.",
                            code="NOT_CHECKABLE")
    flags = appointment_flags(appt, now)
    if not flags["can_check_in"]:
        appt_day = flags["check_in_date"]
        if appt_day != clock.to_local(now).date():
            raise ConflictError(
                f"Check-in opens on the day of the appointment ({appt_day.isoformat()}).",
                code="CHECK_IN_NOT_TODAY", details={"appointment_date": appt_day.isoformat()},
            )
        raise ConflictError("Online check-in for this appointment has closed. Please speak to the hospital desk.",
                            code="CHECK_IN_CLOSED")

    # Atomic status transition: only one check-in can win for this appointment.
    moved = db.execute(
        update(Appointment)
        .where(Appointment.id == appt.id, Appointment.status == AppointmentStatus.BOOKED)
        .values(status=AppointmentStatus.CHECKED_IN, checked_in_at=now, updated_at=now)
        .execution_options(synchronize_session=False)
    )
    if moved.rowcount != 1:
        db.rollback()
        raise ConflictError("This appointment is already checked in.", code="ALREADY_CHECKED_IN")

    day = clock.to_local(appt.slot.start_at).date()
    queue = _get_or_create_queue(db, appt.hospital_id, appt.specialty_id, appt.doctor_id, day)
    number = db.execute(
        update(QueueDay).where(QueueDay.id == queue.id)
        .values(last_token_number=QueueDay.last_token_number + 1)
        .returning(QueueDay.last_token_number)
        .execution_options(synchronize_session=False)
    ).scalar_one()
    token = QueueToken(queue_id=queue.id, appointment_id=appt.id, token_number=number, status=TokenStatus.WAITING,
                       checked_in_at=now, checked_in_by_id=actor.id)
    db.add(token)
    db.commit()
    log_event(logger, "queue.checked_in", appointment_id=appt.id, queue_id=queue.id, token_number=number,
              by_role=actor.role.value)
    return token


# ---------------------------------------------------------------------------
# Views
# ---------------------------------------------------------------------------


def _now_serving(db: Session, queue_id: int) -> int | None:
    return db.scalar(select(QueueToken.token_number).where(QueueToken.queue_id == queue_id,
                                                           QueueToken.status == TokenStatus.CALLED)
                     .order_by(QueueToken.called_at.desc()).limit(1))


def _queue_counts(db: Session, queue_id: int) -> dict[str, int]:
    counts = {s.value: 0 for s in TokenStatus}
    for status, count in db.execute(select(QueueToken.status, func.count()).where(QueueToken.queue_id == queue_id)
                                    .group_by(QueueToken.status)):
        counts[status.value] = count
    return counts


def queue_status_for_appointment(db: Session, user: User, appointment_id: int) -> dict:
    appt = load_appointment(db, appointment_id)
    ensure_can_view(db, user, appt)
    token = appt.token
    if token is None:
        raise NotFoundError("This appointment has not been checked in yet, so no token has been issued.",
                            code="NOT_CHECKED_IN")
    queue = db.scalar(select(QueueDay).where(QueueDay.id == token.queue_id)
                      .options(selectinload(QueueDay.hospital), selectinload(QueueDay.specialty),
                               selectinload(QueueDay.doctor)))
    assert queue is not None
    ahead = 0
    if token.status == TokenStatus.WAITING:
        ahead = db.scalar(select(func.count()).where(
            QueueToken.queue_id == queue.id, QueueToken.status == TokenStatus.WAITING,
            QueueToken.token_number < token.token_number)) or 0
    counts = _queue_counts(db, queue.id)
    return {
        "appointment_id": appt.id,
        "booking_reference": appt.booking_reference,
        "token_number": token.token_number,
        "token_status": token.status.value,
        "checked_in_at": token.checked_in_at,
        "called_at": token.called_at,
        "now_serving": _now_serving(db, queue.id),
        "waiting_ahead": ahead,
        "waiting_total": counts[TokenStatus.WAITING.value],
        "completed_count": counts[TokenStatus.COMPLETED.value],
        "queue": {
            "id": queue.id,
            "service_date": queue.service_date,
            "hospital": {"id": queue.hospital.id, "name": queue.hospital.name, "address": queue.hospital.address,
                         "telephone": queue.hospital.telephone},
            "specialty": {"id": queue.specialty.id, "name": queue.specialty.name, "slug": queue.specialty.slug},
            "doctor": {"id": queue.doctor.id, "full_name": queue.doctor.full_name} if queue.doctor else None,
        },
        "slot_start_at": appt.slot.start_at,
        "slot_end_at": appt.slot.end_at,
        "is_demo": appt.slot.is_demo,
    }


def list_queues(db: Session, user: User, hospital_id: int, day: date | None = None) -> list[dict]:
    ensure_hospital_access(db, user, hospital_id)
    day = day or clock.local_today()
    queues = list(db.scalars(
        select(QueueDay).where(QueueDay.hospital_id == hospital_id, QueueDay.service_date == day)
        .options(selectinload(QueueDay.specialty), selectinload(QueueDay.doctor),
                 selectinload(QueueDay.tokens).selectinload(QueueToken.appointment).selectinload(Appointment.patient),
                 selectinload(QueueDay.tokens).selectinload(QueueToken.appointment).selectinload(Appointment.slot))
        .order_by(QueueDay.specialty_id, QueueDay.doctor_id)
    ))
    out = []
    for q in queues:
        counts = {s.value: 0 for s in TokenStatus}
        for t in q.tokens:
            counts[t.status.value] += 1
        out.append({
            "id": q.id,
            "service_date": q.service_date,
            "is_today": q.service_date == clock.local_today(),
            "specialty": {"id": q.specialty.id, "name": q.specialty.name, "slug": q.specialty.slug},
            "doctor": {"id": q.doctor.id, "full_name": q.doctor.full_name} if q.doctor else None,
            "now_serving": next((t.token_number for t in sorted(q.tokens, key=lambda t: t.called_at or clock.now_utc(),
                                                                 reverse=True) if t.status == TokenStatus.CALLED), None),
            "counts": counts,
            "tokens": [
                {
                    "id": t.id,
                    "token_number": t.token_number,
                    "status": t.status.value,
                    "checked_in_at": t.checked_in_at,
                    "called_at": t.called_at,
                    "completed_at": t.completed_at,
                    "appointment_id": t.appointment_id,
                    "booking_reference": t.appointment.booking_reference,
                    "patient_name": t.appointment.patient.full_name,
                    "slot_start_at": t.appointment.slot.start_at,
                    "is_demo": t.appointment.slot.is_demo,
                }
                for t in sorted(q.tokens, key=lambda t: t.token_number)
            ],
        })
    return out


# ---------------------------------------------------------------------------
# Staff queue controls
# ---------------------------------------------------------------------------


def _lock_queue(db: Session, queue_id: int) -> None:
    """Take the queue row's write lock (no-op UPDATE) so check-then-act below is serialised.

    SQLite: acquires the database write lock. PostgreSQL: row lock on the queue.
    """
    db.execute(update(QueueDay).where(QueueDay.id == queue_id)
               .values(last_token_number=QueueDay.last_token_number)
               .execution_options(synchronize_session=False))


def _load_queue_for_staff(db: Session, user: User, queue_id: int) -> QueueDay:
    queue = db.get(QueueDay, queue_id)
    if queue is None:
        raise NotFoundError("Queue not found.")
    ensure_hospital_access(db, user, queue.hospital_id)
    return queue


def call_next(db: Session, user: User, queue_id: int) -> QueueToken:
    queue = _load_queue_for_staff(db, user, queue_id)
    if queue.service_date != clock.local_today():
        raise ConflictError("Only today's queue can be advanced.", code="QUEUE_NOT_TODAY")
    now = clock.now_utc()
    _lock_queue(db, queue_id)
    in_progress = db.scalar(select(QueueToken.token_number).where(
        QueueToken.queue_id == queue_id, QueueToken.status == TokenStatus.CALLED).limit(1))
    if in_progress is not None:
        db.rollback()
        raise ConflictError(f"Token {in_progress} is still with the clinician. Complete or skip it first.",
                            code="TOKEN_IN_PROGRESS")
    token = db.scalar(select(QueueToken).where(QueueToken.queue_id == queue_id, QueueToken.status == TokenStatus.WAITING)
                      .order_by(QueueToken.token_number).limit(1))
    if token is None:
        db.rollback()
        raise ConflictError("No patients are waiting in this queue.", code="QUEUE_EMPTY")
    db.execute(update(QueueToken).where(QueueToken.id == token.id, QueueToken.status == TokenStatus.WAITING)
               .values(status=TokenStatus.CALLED, called_at=now).execution_options(synchronize_session=False))
    db.execute(update(Appointment).where(Appointment.id == token.appointment_id,
                                         Appointment.status == AppointmentStatus.CHECKED_IN)
               .values(status=AppointmentStatus.IN_CONSULTATION, updated_at=now)
               .execution_options(synchronize_session=False))
    db.commit()
    db.refresh(token)
    log_event(logger, "queue.called", queue_id=queue_id, token_number=token.token_number, by_user=user.id)
    return token


def _finish_token(db: Session, user: User, token_id: int, token_status: TokenStatus,
                  appt_status: AppointmentStatus, event: str) -> QueueToken:
    token = db.get(QueueToken, token_id)
    if token is None:
        raise NotFoundError("Token not found.")
    _load_queue_for_staff(db, user, token.queue_id)
    now = clock.now_utc()
    _lock_queue(db, token.queue_id)
    moved = db.execute(update(QueueToken).where(QueueToken.id == token_id, QueueToken.status == TokenStatus.CALLED)
                       .values(status=token_status, completed_at=now).execution_options(synchronize_session=False))
    if moved.rowcount != 1:
        db.rollback()
        raise ConflictError("Only a token that has been called can be completed or skipped.", code="TOKEN_NOT_CALLED")
    values = {"status": appt_status, "updated_at": now}
    if appt_status == AppointmentStatus.COMPLETED:
        values["completed_at"] = now
    db.execute(update(Appointment).where(Appointment.id == token.appointment_id,
                                         Appointment.status == AppointmentStatus.IN_CONSULTATION)
               .values(**values).execution_options(synchronize_session=False))
    db.commit()
    db.refresh(token)
    log_event(logger, event, queue_id=token.queue_id, token_number=token.token_number, by_user=user.id)
    return token


def complete_token(db: Session, user: User, token_id: int) -> QueueToken:
    return _finish_token(db, user, token_id, TokenStatus.COMPLETED, AppointmentStatus.COMPLETED, "queue.completed")


def skip_token(db: Session, user: User, token_id: int) -> QueueToken:
    return _finish_token(db, user, token_id, TokenStatus.SKIPPED, AppointmentStatus.NO_SHOW, "queue.skipped")


def mark_no_show(db: Session, user: User, appointment_id: int) -> Appointment:
    """Staff: a BOOKED appointment whose start time has passed without check-in."""
    appt = load_appointment(db, appointment_id)
    if user.role == UserRole.PATIENT:
        raise ForbiddenError("Only hospital staff can mark a no-show.")
    ensure_hospital_access(db, user, appt.hospital_id)
    now = clock.now_utc()
    if appt.slot.start_at > now:
        raise ConflictError("An appointment can only be marked as no-show after its start time.", code="NOT_STARTED")
    moved = db.execute(update(Appointment).where(Appointment.id == appt.id, Appointment.status == AppointmentStatus.BOOKED)
                       .values(status=AppointmentStatus.NO_SHOW, updated_at=now)
                       .execution_options(synchronize_session=False))
    if moved.rowcount != 1:
        db.rollback()
        raise ConflictError("Only booked (not checked-in) appointments can be marked as no-show.", code="INVALID_TRANSITION")
    db.commit()
    log_event(logger, "appointment.no_show", appointment_id=appt.id, by_user=user.id)
    db.expire_all()
    return load_appointment(db, appt.id)


def staff_appointments(db: Session, user: User, hospital_id: int, day: date | None,
                       status: AppointmentStatus | None = None) -> list[Appointment]:
    ensure_hospital_access(db, user, hospital_id)
    stmt = appointment_query().join(AppointmentSlot, Appointment.slot_id == AppointmentSlot.id).where(
        Appointment.hospital_id == hospital_id)
    if day is not None:
        start, end = clock.local_day_bounds_utc(day)
        stmt = stmt.where(AppointmentSlot.start_at >= start, AppointmentSlot.start_at < end)
    if status is not None:
        stmt = stmt.where(Appointment.status == status)
    return list(db.scalars(stmt.order_by(AppointmentSlot.start_at, Appointment.id)))
