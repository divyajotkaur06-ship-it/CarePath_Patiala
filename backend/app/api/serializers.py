from __future__ import annotations

from app.core import clock
from app.models import Appointment
from app.schemas.domain import AppointmentOut, DoctorBrief, HospitalContact, SpecialtyRef, TokenBrief
from app.services.booking_service import CANCELLATION_POLICY, appointment_flags
from app.services.hospital_service import telephone_note


def appointment_out(appt: Appointment, include_patient: bool = False) -> AppointmentOut:
    flags = appointment_flags(appt, clock.now_utc())
    token = appt.token
    return AppointmentOut(
        id=appt.id,
        booking_reference=appt.booking_reference,
        status=appt.status,
        created_at=appt.created_at,
        cancelled_at=appt.cancelled_at,
        cancellation_reason=appt.cancellation_reason,
        checked_in_at=appt.checked_in_at,
        completed_at=appt.completed_at,
        start_at=appt.slot.start_at,
        end_at=appt.slot.end_at,
        is_demo=appt.slot.is_demo,
        hospital=HospitalContact(id=appt.hospital.id, name=appt.hospital.name, address=appt.hospital.address,
                                 telephone=appt.hospital.telephone, telephone_note=telephone_note(appt.hospital),
                                 category=appt.hospital.category),
        specialty=SpecialtyRef.model_validate(appt.specialty),
        doctor=DoctorBrief(id=appt.doctor.id, full_name=appt.doctor.full_name, qualification=appt.doctor.qualification)
        if appt.doctor else None,
        patient_name=appt.patient.full_name if include_patient else None,
        token=TokenBrief(id=token.id, token_number=token.token_number, status=token.status.value,
                         queue_id=token.queue_id, checked_in_at=token.checked_in_at) if token else None,
        cancellation_policy=CANCELLATION_POLICY,
        **flags,
    )
