"""Request/response schemas for directory, slots, doctors, appointments and queues."""

from __future__ import annotations

from datetime import date, datetime, time

from pydantic import BaseModel, Field, field_validator

from app.models import AppointmentStatus, HospitalCategory, SlotStatus
from app.schemas.common import ORMModel, PersonName


# ---------------------------------------------------------------------------
# Specialties & hospitals
# ---------------------------------------------------------------------------


class SpecialtyRef(ORMModel):
    id: int
    slug: str
    name: str


class SpecialtyOut(SpecialtyRef):
    description: str | None = None
    body_system: str | None = None
    is_bookable: bool
    is_active: bool
    hospital_count: int = 0


class HospitalSummary(BaseModel):
    id: int
    name: str
    category: HospitalCategory
    address: str | None
    locality: str | None
    pincode: str | None
    telephone: str | None
    telephone_note: str | None = None
    verification_source_url: str | None
    is_multispeciality: bool
    specialties: list[SpecialtyRef]
    available_slot_count: int = 0
    match_tier: str | None = None
    match_tier_label: str | None = None


class HospitalPage(BaseModel):
    items: list[HospitalSummary]
    total: int
    page: int
    page_size: int


class DepartmentOut(BaseModel):
    id: int
    slug: str
    name: str
    is_bookable: bool
    link_source: str
    source_terms: str | None
    available_slot_count: int
    next_available_at: datetime | None


class DoctorBrief(BaseModel):
    id: int
    full_name: str
    qualification: str | None = None
    specialties: list[SpecialtyRef] = []


class DataNote(BaseModel):
    code: str
    message: str


class HospitalDetail(HospitalSummary):
    district: str | None
    state: str | None
    specialty_raw: str | None
    departments: list[DepartmentOut]
    doctors: list[DoctorBrief]
    source_file: str | None
    source_row: int | None
    imported_at: datetime | None
    manually_edited_at: datetime | None
    data_notes: list[DataNote]
    is_active: bool


class FacetValue(BaseModel):
    value: str
    count: int


class HospitalFacets(BaseModel):
    categories: dict[str, int]
    localities: list[FacetValue]
    pincodes: list[FacetValue]
    total: int


# ---------------------------------------------------------------------------
# Doctors
# ---------------------------------------------------------------------------


class DoctorCreate(BaseModel):
    hospital_id: int
    full_name: PersonName
    qualification: str | None = Field(default=None, max_length=160)
    registration_number: str | None = Field(default=None, max_length=64)
    specialty_ids: list[int] = Field(min_length=1, max_length=10)


class DoctorUpdate(BaseModel):
    full_name: PersonName | None = None
    qualification: str | None = Field(default=None, max_length=160)
    registration_number: str | None = Field(default=None, max_length=64)
    specialty_ids: list[int] | None = Field(default=None, min_length=1, max_length=10)
    is_active: bool | None = None


class DoctorOut(BaseModel):
    id: int
    hospital_id: int
    full_name: str
    qualification: str | None
    registration_number: str | None
    is_active: bool
    specialties: list[SpecialtyRef]
    created_at: datetime

    @classmethod
    def from_model(cls, d) -> "DoctorOut":
        return cls(id=d.id, hospital_id=d.hospital_id, full_name=d.full_name, qualification=d.qualification,
                   registration_number=d.registration_number, is_active=d.is_active, created_at=d.created_at,
                   specialties=[SpecialtyRef.model_validate(l.specialty) for l in d.specialty_links])


class DoctorUpdateResult(BaseModel):
    doctor: DoctorOut
    blocked_future_slots: int


# ---------------------------------------------------------------------------
# Slots
# ---------------------------------------------------------------------------


class SlotCreate(BaseModel):
    hospital_id: int
    specialty_id: int
    doctor_id: int | None = None
    start_at: datetime
    end_at: datetime
    note: str | None = Field(default=None, max_length=255)


class SlotBulkCreate(BaseModel):
    hospital_id: int
    specialty_id: int
    doctor_id: int | None = None
    date: date
    start_time: time
    end_time: time
    duration_minutes: int = Field(ge=5, le=240)
    note: str | None = Field(default=None, max_length=255)


class SlotUpdate(BaseModel):
    start_at: datetime | None = None
    end_at: datetime | None = None
    doctor_id: int | None = None
    clear_doctor: bool = False
    note: str | None = Field(default=None, max_length=255)


class SlotOut(BaseModel):
    id: int
    hospital_id: int
    hospital_name: str
    specialty: SpecialtyRef
    doctor: DoctorBrief | None
    start_at: datetime
    end_at: datetime
    status: SlotStatus
    capacity: int
    is_demo: bool
    note: str | None

    @classmethod
    def from_model(cls, s) -> "SlotOut":
        return cls(
            id=s.id, hospital_id=s.hospital_id, hospital_name=s.hospital.name,
            specialty=SpecialtyRef.model_validate(s.specialty),
            doctor=DoctorBrief(id=s.doctor.id, full_name=s.doctor.full_name, qualification=s.doctor.qualification)
            if s.doctor else None,
            start_at=s.start_at, end_at=s.end_at, status=s.status, capacity=s.capacity, is_demo=s.is_demo, note=s.note,
        )


class SkippedSlot(BaseModel):
    start_at: datetime
    reason: str


class BulkSlotResult(BaseModel):
    created: list[SlotOut]
    skipped: list[SkippedSlot]


# ---------------------------------------------------------------------------
# Appointments & queue
# ---------------------------------------------------------------------------


class BookingRequest(BaseModel):
    slot_id: int


class CancelRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=255)
    release_slot: bool | None = None

    @field_validator("reason")
    @classmethod
    def _strip(cls, v: str | None) -> str | None:
        return v.strip() or None if v else None


class HospitalContact(BaseModel):
    id: int
    name: str
    address: str | None
    telephone: str | None
    telephone_note: str | None = None
    category: HospitalCategory


class TokenBrief(BaseModel):
    id: int
    token_number: int
    status: str
    queue_id: int
    checked_in_at: datetime


class AppointmentOut(BaseModel):
    id: int
    booking_reference: str
    status: AppointmentStatus
    created_at: datetime
    cancelled_at: datetime | None
    cancellation_reason: str | None
    checked_in_at: datetime | None
    completed_at: datetime | None
    start_at: datetime
    end_at: datetime
    is_demo: bool
    hospital: HospitalContact
    specialty: SpecialtyRef
    doctor: DoctorBrief | None
    patient_name: str | None = None
    token: TokenBrief | None
    can_cancel: bool
    can_check_in: bool
    check_in_date: date
    check_in_state: str
    cancellation_policy: str


class CheckInRequest(BaseModel):
    appointment_id: int


class QueueHospital(BaseModel):
    id: int
    name: str
    address: str | None
    telephone: str | None


class QueueInfo(BaseModel):
    id: int
    service_date: date
    hospital: QueueHospital
    specialty: SpecialtyRef
    doctor: DoctorBrief | None


class QueueStatusOut(BaseModel):
    appointment_id: int
    booking_reference: str
    token_number: int
    token_status: str
    checked_in_at: datetime
    called_at: datetime | None
    now_serving: int | None
    waiting_ahead: int
    waiting_total: int
    completed_count: int
    queue: QueueInfo
    slot_start_at: datetime
    slot_end_at: datetime
    is_demo: bool


class StaffTokenOut(BaseModel):
    id: int
    token_number: int
    status: str
    checked_in_at: datetime
    called_at: datetime | None
    completed_at: datetime | None
    appointment_id: int
    booking_reference: str
    patient_name: str
    slot_start_at: datetime
    is_demo: bool


class StaffQueueOut(BaseModel):
    id: int
    service_date: date
    is_today: bool
    specialty: SpecialtyRef
    doctor: DoctorBrief | None
    now_serving: int | None
    counts: dict[str, int]
    tokens: list[StaffTokenOut]


class TokenActionOut(BaseModel):
    id: int
    queue_id: int
    token_number: int
    status: str
    called_at: datetime | None
    completed_at: datetime | None
