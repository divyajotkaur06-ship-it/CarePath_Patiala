"""Doctors, slots, appointments, check-in and queues."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query, status

from app.api.deps import DB, CurrentUser, OptionalUser, PatientUser, StaffOrAdmin
from app.api.serializers import appointment_out
from app.core.config import get_settings
from app.core.errors import ForbiddenError
from app.models import UserRole
from app.schemas.domain import (
    AppointmentOut,
    BookingRequest,
    BulkSlotResult,
    CancelRequest,
    CheckInRequest,
    DoctorCreate,
    DoctorOut,
    DoctorUpdate,
    DoctorUpdateResult,
    QueueStatusOut,
    SlotBulkCreate,
    SlotCreate,
    SlotOut,
    SlotUpdate,
    StaffQueueOut,
    TokenActionOut,
)
from app.services import booking_service, queue_service, slot_service
from app.services.access import ensure_hospital_access

doctors = APIRouter(prefix="/doctors", tags=["doctors"])
slots = APIRouter(prefix="/slots", tags=["slots"])
appointments = APIRouter(prefix="/appointments", tags=["appointments"])
checkin = APIRouter(prefix="/checkin", tags=["check-in"])
queues = APIRouter(prefix="/queues", tags=["queues"])


# --- Doctors -----------------------------------------------------------------------


@doctors.get("", response_model=list[DoctorOut])
def list_doctors(db: DB, user: OptionalUser, hospital_id: int, include_inactive: bool = False) -> list[DoctorOut]:
    if include_inactive:
        if user is None or user.role == UserRole.PATIENT:
            raise ForbiddenError("Only hospital staff can list inactive doctor profiles.")
        ensure_hospital_access(db, user, hospital_id)
    return [DoctorOut.from_model(d) for d in slot_service.list_doctors(db, hospital_id, include_inactive)]


@doctors.post("", response_model=DoctorOut, status_code=status.HTTP_201_CREATED)
def create_doctor(body: DoctorCreate, user: StaffOrAdmin, db: DB) -> DoctorOut:
    doctor = slot_service.create_doctor(db, user, hospital_id=body.hospital_id, full_name=body.full_name,
                                        qualification=body.qualification, registration_number=body.registration_number,
                                        specialty_ids=body.specialty_ids)
    return DoctorOut.from_model(doctor)


@doctors.patch("/{doctor_id}", response_model=DoctorUpdateResult)
def update_doctor(doctor_id: int, body: DoctorUpdate, user: StaffOrAdmin, db: DB) -> DoctorUpdateResult:
    res = slot_service.update_doctor(db, user, doctor_id, full_name=body.full_name, qualification=body.qualification,
                                     registration_number=body.registration_number, specialty_ids=body.specialty_ids,
                                     is_active=body.is_active)
    return DoctorUpdateResult(doctor=DoctorOut.from_model(res["doctor"]), blocked_future_slots=res["blocked_future_slots"])


# --- Slots -------------------------------------------------------------------------


@slots.get("", response_model=list[SlotOut])
def public_slots(
    db: DB, hospital_id: int, specialty_id: int | None = None, doctor_id: int | None = None,
    date_from: date | None = None, date_to: date | None = None,
) -> list[SlotOut]:
    """Future AVAILABLE slots only."""
    rows = slot_service.list_public_slots(db, hospital_id=hospital_id, specialty_id=specialty_id, doctor_id=doctor_id,
                                          date_from=date_from, date_to=date_to)
    return [SlotOut.from_model(s) for s in rows]


@slots.post("", response_model=SlotOut, status_code=status.HTTP_201_CREATED)
def create_slot(body: SlotCreate, user: StaffOrAdmin, db: DB) -> SlotOut:
    slot = slot_service.create_slot(db, user, hospital_id=body.hospital_id, specialty_id=body.specialty_id,
                                    doctor_id=body.doctor_id, start_at=body.start_at, end_at=body.end_at,
                                    is_demo=bool(get_settings().demo_mode), note=body.note)
    return SlotOut.from_model(slot_service.get_slot_for_staff(db, user, slot.id))


@slots.post("/bulk", response_model=BulkSlotResult, status_code=status.HTTP_201_CREATED)
def bulk_create(body: SlotBulkCreate, user: StaffOrAdmin, db: DB) -> dict:
    res = slot_service.bulk_create_slots(db, user, hospital_id=body.hospital_id, specialty_id=body.specialty_id,
                                         doctor_id=body.doctor_id, day=body.date, start_time=body.start_time,
                                         end_time=body.end_time, duration_minutes=body.duration_minutes,
                                         is_demo=bool(get_settings().demo_mode), note=body.note)
    created = [SlotOut.from_model(slot_service.get_slot_for_staff(db, user, s.id)) for s in res["created"]]
    return {"created": created, "skipped": res["skipped"]}


@slots.patch("/{slot_id}", response_model=SlotOut)
def update_slot(slot_id: int, body: SlotUpdate, user: StaffOrAdmin, db: DB) -> SlotOut:
    slot = slot_service.update_slot(db, user, slot_id, start_at=body.start_at, end_at=body.end_at,
                                    doctor_id=body.doctor_id, clear_doctor=body.clear_doctor, note=body.note)
    return SlotOut.from_model(slot)


@slots.post("/{slot_id}/{action}", response_model=SlotOut)
def slot_action(slot_id: int, action: str, user: StaffOrAdmin, db: DB) -> SlotOut:
    """action: block | unblock | cancel"""
    return SlotOut.from_model(slot_service.change_slot_status(db, user, slot_id, action))


# --- Appointments --------------------------------------------------------------------


@appointments.post("", response_model=AppointmentOut, status_code=status.HTTP_201_CREATED)
def book(body: BookingRequest, user: PatientUser, db: DB) -> AppointmentOut:
    return appointment_out(booking_service.book_slot(db, user, body.slot_id))


@appointments.get("", response_model=list[AppointmentOut])
def my_appointments(user: PatientUser, db: DB,
                    scope: str = Query(default="all", pattern="^(all|upcoming|past)$")) -> list[AppointmentOut]:
    return [appointment_out(a) for a in booking_service.list_patient_appointments(db, user, scope)]


@appointments.get("/{appointment_id}", response_model=AppointmentOut)
def get_appointment(appointment_id: int, user: CurrentUser, db: DB) -> AppointmentOut:
    appt = booking_service.get_appointment(db, user, appointment_id)
    return appointment_out(appt, include_patient=user.role != UserRole.PATIENT)


@appointments.post("/{appointment_id}/cancel", response_model=AppointmentOut)
def cancel(appointment_id: int, user: CurrentUser, db: DB, body: CancelRequest | None = None) -> AppointmentOut:
    body = body or CancelRequest()
    release = body.release_slot if user.role != UserRole.PATIENT else None
    appt = booking_service.cancel_appointment(db, user, appointment_id, body.reason, release)
    return appointment_out(appt, include_patient=user.role != UserRole.PATIENT)


# --- Check-in & queues -----------------------------------------------------------------


@checkin.post("", response_model=QueueStatusOut, status_code=status.HTTP_201_CREATED)
def check_in(body: CheckInRequest, user: CurrentUser, db: DB) -> dict:
    """Same-day check-in by the patient (own appointment) or by staff of that hospital. Issues the token."""
    queue_service.check_in(db, user, body.appointment_id)
    return queue_service.queue_status_for_appointment(db, user, body.appointment_id)


@queues.get("/appointments/{appointment_id}", response_model=QueueStatusOut)
def appointment_queue(appointment_id: int, user: CurrentUser, db: DB) -> dict:
    return queue_service.queue_status_for_appointment(db, user, appointment_id)


@queues.get("", response_model=list[StaffQueueOut])
def hospital_queues(hospital_id: int, user: StaffOrAdmin, db: DB, day: date | None = Query(default=None, alias="date")) -> list[dict]:
    return queue_service.list_queues(db, user, hospital_id, day)


def _token_out(token) -> TokenActionOut:
    return TokenActionOut(id=token.id, queue_id=token.queue_id, token_number=token.token_number,
                          status=token.status.value, called_at=token.called_at, completed_at=token.completed_at)


@queues.post("/{queue_id}/call-next", response_model=TokenActionOut)
def call_next(queue_id: int, user: StaffOrAdmin, db: DB) -> TokenActionOut:
    return _token_out(queue_service.call_next(db, user, queue_id))


@queues.post("/tokens/{token_id}/complete", response_model=TokenActionOut)
def complete(token_id: int, user: StaffOrAdmin, db: DB) -> TokenActionOut:
    return _token_out(queue_service.complete_token(db, user, token_id))


@queues.post("/tokens/{token_id}/skip", response_model=TokenActionOut)
def skip(token_id: int, user: StaffOrAdmin, db: DB) -> TokenActionOut:
    return _token_out(queue_service.skip_token(db, user, token_id))
