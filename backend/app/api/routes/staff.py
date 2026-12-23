from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.deps import DB, StaffOrAdmin
from app.api.serializers import appointment_out
from app.models import AppointmentStatus, Hospital, SlotStatus, UserRole
from app.schemas.auth import AssignedHospital
from app.schemas.domain import AppointmentOut, CancelRequest, DoctorOut, SlotOut
from app.services import booking_service, queue_service, slot_service, staff_service
from app.services.access import ensure_hospital_access, staff_hospital_ids

router = APIRouter(prefix="/staff", tags=["staff"])


@router.get("/hospitals", response_model=list[AssignedHospital])
def my_hospitals(user: StaffOrAdmin, db: DB) -> list[dict]:
    if user.role == UserRole.ADMIN:
        return []  # admins manage hospitals from the admin console
    ids = staff_hospital_ids(db, user)
    return [{"id": h.id, "name": h.name} for h in db.scalars(select(Hospital).where(Hospital.id.in_(ids)).order_by(Hospital.name))]


@router.get("/hospitals/{hospital_id}/dashboard")
def hospital_dashboard(hospital_id: int, user: StaffOrAdmin, db: DB,
                       day: date | None = Query(default=None, alias="date")) -> dict:
    return staff_service.dashboard(db, user, hospital_id, day)


@router.get("/hospitals/{hospital_id}/appointments", response_model=list[AppointmentOut])
def hospital_appointments(hospital_id: int, user: StaffOrAdmin, db: DB,
                          day: date | None = Query(default=None, alias="date"),
                          status: AppointmentStatus | None = None) -> list[AppointmentOut]:
    return [appointment_out(a, include_patient=True)
            for a in queue_service.staff_appointments(db, user, hospital_id, day, status)]


@router.get("/hospitals/{hospital_id}/slots", response_model=list[SlotOut])
def hospital_slots(hospital_id: int, user: StaffOrAdmin, db: DB, date_from: date | None = None,
                   date_to: date | None = None, specialty_id: int | None = None,
                   status: SlotStatus | None = None) -> list[SlotOut]:
    rows = slot_service.list_staff_slots(db, user, hospital_id=hospital_id, date_from=date_from, date_to=date_to,
                                         specialty_id=specialty_id, status=status)
    return [SlotOut.from_model(s) for s in rows]


@router.get("/hospitals/{hospital_id}/doctors", response_model=list[DoctorOut])
def hospital_doctors(hospital_id: int, user: StaffOrAdmin, db: DB) -> list[DoctorOut]:
    ensure_hospital_access(db, user, hospital_id)
    return [DoctorOut.from_model(d) for d in slot_service.list_doctors(db, hospital_id, include_inactive=True)]


@router.post("/appointments/{appointment_id}/cancel", response_model=AppointmentOut)
def staff_cancel(appointment_id: int, user: StaffOrAdmin, db: DB, body: CancelRequest | None = None) -> AppointmentOut:
    body = body or CancelRequest()
    appt = booking_service.load_appointment(db, appointment_id)
    ensure_hospital_access(db, user, appt.hospital_id)
    appt = booking_service.cancel_appointment(db, user, appointment_id, body.reason, body.release_slot)
    return appointment_out(appt, include_patient=True)


@router.post("/appointments/{appointment_id}/no-show", response_model=AppointmentOut)
def staff_no_show(appointment_id: int, user: StaffOrAdmin, db: DB) -> AppointmentOut:
    return appointment_out(queue_service.mark_no_show(db, user, appointment_id), include_patient=True)
