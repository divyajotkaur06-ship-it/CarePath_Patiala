"""Relational schema.

Provenance matters here:
* ``Hospital`` / ``Specialty`` / ``HospitalSpecialty(source=IMPORT)`` come from the
  source workbook (read-only) via the importer.
* ``Doctor``, ``AppointmentSlot``, ``Appointment``, ``QueueDay``, ``QueueToken`` are
  created by application workflows only. Nothing in the workbook describes them.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core import clock
from app.db.base import Base, UTCDateTime
from app.models.enums import (
    AppointmentStatus,
    HospitalCategory,
    ImportStatus,
    LinkSource,
    SlotStatus,
    SpecialtySource,
    TokenStatus,
    UserRole,
)


def _enum(enum_cls, name: str):
    return Enum(enum_cls, name=name, native_enum=False, length=32, validate_strings=True,
                values_callable=lambda e: [m.value for m in e])


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=clock.now_utc, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, default=clock.now_utc, onupdate=clock.now_utc, nullable=False
    )


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(_enum(UserRole, "user_role"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Incremented on logout / deactivation / role change to revoke issued JWTs.
    token_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    patient_profile: Mapped[PatientProfile | None] = relationship(back_populates="user", uselist=False)
    hospital_assignments: Mapped[list[StaffHospitalAssignment]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class PatientProfile(TimestampMixin, Base):
    """Deliberately minimal: no medical history, identifiers, insurance or payment data."""

    __tablename__ = "patient_profiles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    phone: Mapped[str | None] = mapped_column(String(20))

    user: Mapped[User] = relationship(back_populates="patient_profile")


class StaffHospitalAssignment(Base):
    __tablename__ = "staff_hospital_assignments"
    __table_args__ = (UniqueConstraint("user_id", "hospital_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    hospital_id: Mapped[int] = mapped_column(ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=clock.now_utc, nullable=False)

    user: Mapped[User] = relationship(back_populates="hospital_assignments")
    hospital: Mapped[Hospital] = relationship()


# ---------------------------------------------------------------------------
# Directory (source data)
# ---------------------------------------------------------------------------


class Hospital(TimestampMixin, Base):
    __tablename__ = "hospitals"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Deterministic key (normalised name + address) used to make re-imports idempotent.
    source_key: Mapped[str] = mapped_column(String(400), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    category: Mapped[HospitalCategory] = mapped_column(_enum(HospitalCategory, "hospital_category"), nullable=False)
    category_raw: Mapped[str | None] = mapped_column(String(255))
    specialty_raw: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    locality: Mapped[str | None] = mapped_column(String(80), index=True)  # derived from address text only
    district: Mapped[str | None] = mapped_column(String(80))
    state: Mapped[str | None] = mapped_column(String(80))
    pincode: Mapped[str | None] = mapped_column(String(12), index=True)
    telephone: Mapped[str | None] = mapped_column(String(255))
    verification_source_url: Mapped[str | None] = mapped_column(Text)  # only a real http(s) URL
    verification_source_raw: Mapped[str | None] = mapped_column(Text)
    is_multispeciality: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source_file: Mapped[str | None] = mapped_column(String(255))
    source_row: Mapped[int | None] = mapped_column(Integer)
    raw_record: Mapped[str | None] = mapped_column(Text)  # JSON of the original cells
    imported_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    manually_edited_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    specialty_links: Mapped[list[HospitalSpecialty]] = relationship(
        back_populates="hospital", cascade="all, delete-orphan"
    )


class Specialty(TimestampMixin, Base):
    __tablename__ = "specialties"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    body_system: Mapped[str | None] = mapped_column(String(80))
    is_bookable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source: Mapped[SpecialtySource] = mapped_column(_enum(SpecialtySource, "specialty_source"), nullable=False)


class HospitalSpecialty(Base):
    __tablename__ = "hospital_specialties"
    __table_args__ = (UniqueConstraint("hospital_id", "specialty_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    hospital_id: Mapped[int] = mapped_column(ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True)
    specialty_id: Mapped[int] = mapped_column(ForeignKey("specialties.id", ondelete="CASCADE"), nullable=False, index=True)
    source: Mapped[LinkSource] = mapped_column(_enum(LinkSource, "link_source"), nullable=False)
    # Original workbook terms that mapped to this specialty (sub-service metadata).
    source_terms: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=clock.now_utc, nullable=False)

    hospital: Mapped[Hospital] = relationship(back_populates="specialty_links")
    specialty: Mapped[Specialty] = relationship()


# ---------------------------------------------------------------------------
# Application-created operational data
# ---------------------------------------------------------------------------


class Doctor(TimestampMixin, Base):
    """Real clinician records entered by authorised hospital staff/admin. Never imported or seeded."""

    __tablename__ = "doctors"

    id: Mapped[int] = mapped_column(primary_key=True)
    hospital_id: Mapped[int] = mapped_column(ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    qualification: Mapped[str | None] = mapped_column(String(160))
    registration_number: Mapped[str | None] = mapped_column(String(64))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    specialty_links: Mapped[list[DoctorSpecialty]] = relationship(cascade="all, delete-orphan")


class DoctorSpecialty(Base):
    __tablename__ = "doctor_specialties"
    __table_args__ = (UniqueConstraint("doctor_id", "specialty_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    doctor_id: Mapped[int] = mapped_column(ForeignKey("doctors.id", ondelete="CASCADE"), nullable=False, index=True)
    specialty_id: Mapped[int] = mapped_column(ForeignKey("specialties.id", ondelete="CASCADE"), nullable=False)

    specialty: Mapped[Specialty] = relationship()


class AppointmentSlot(TimestampMixin, Base):
    __tablename__ = "appointment_slots"
    __table_args__ = (
        CheckConstraint("start_at < end_at", name="start_before_end"),
        CheckConstraint("capacity >= 1", name="capacity_positive"),
        Index("ix_slots_hospital_specialty_start", "hospital_id", "specialty_id", "start_at"),
        Index("ix_slots_doctor_start", "doctor_id", "start_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    hospital_id: Mapped[int] = mapped_column(ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False)
    specialty_id: Mapped[int] = mapped_column(ForeignKey("specialties.id"), nullable=False)
    doctor_id: Mapped[int | None] = mapped_column(ForeignKey("doctors.id", ondelete="SET NULL"))
    start_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    end_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    status: Mapped[SlotStatus] = mapped_column(_enum(SlotStatus, "slot_status"), nullable=False, default=SlotStatus.AVAILABLE)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # True for development/demo availability; the UI labels these as not published by the hospital.
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    note: Mapped[str | None] = mapped_column(String(255))
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    hospital: Mapped[Hospital] = relationship()
    specialty: Mapped[Specialty] = relationship()
    doctor: Mapped[Doctor | None] = relationship()


class Appointment(TimestampMixin, Base):
    __tablename__ = "appointments"
    __table_args__ = (
        # At most one non-cancelled appointment per (capacity-1) slot, enforced by the DB.
        Index(
            "uq_appointments_active_slot",
            "slot_id",
            unique=True,
            sqlite_where=text("status <> 'CANCELLED'"),
            postgresql_where=text("status <> 'CANCELLED'"),
        ),
        Index("ix_appointments_patient", "patient_id"),
        Index("ix_appointments_hospital_status", "hospital_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_reference: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    slot_id: Mapped[int] = mapped_column(ForeignKey("appointment_slots.id"), nullable=False)
    hospital_id: Mapped[int] = mapped_column(ForeignKey("hospitals.id"), nullable=False)
    specialty_id: Mapped[int] = mapped_column(ForeignKey("specialties.id"), nullable=False)
    doctor_id: Mapped[int | None] = mapped_column(ForeignKey("doctors.id", ondelete="SET NULL"))
    status: Mapped[AppointmentStatus] = mapped_column(
        _enum(AppointmentStatus, "appointment_status"), nullable=False, default=AppointmentStatus.BOOKED
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    cancelled_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    cancellation_reason: Mapped[str | None] = mapped_column(String(255))
    checked_in_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    patient: Mapped[User] = relationship(foreign_keys=[patient_id])
    slot: Mapped[AppointmentSlot] = relationship()
    hospital: Mapped[Hospital] = relationship()
    specialty: Mapped[Specialty] = relationship()
    doctor: Mapped[Doctor | None] = relationship()
    token: Mapped[QueueToken | None] = relationship(back_populates="appointment", uselist=False)


class QueueDay(Base):
    """One queue per hospital + specialty (+ doctor when the slot names one) + local calendar date."""

    __tablename__ = "queue_days"

    id: Mapped[int] = mapped_column(primary_key=True)
    scope_key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    hospital_id: Mapped[int] = mapped_column(ForeignKey("hospitals.id"), nullable=False, index=True)
    specialty_id: Mapped[int] = mapped_column(ForeignKey("specialties.id"), nullable=False)
    doctor_id: Mapped[int | None] = mapped_column(ForeignKey("doctors.id", ondelete="SET NULL"))
    service_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    # Atomic counter used for token allocation (UPDATE ... SET n = n + 1 RETURNING n).
    last_token_number: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=clock.now_utc, nullable=False)

    hospital: Mapped[Hospital] = relationship()
    specialty: Mapped[Specialty] = relationship()
    doctor: Mapped[Doctor | None] = relationship()
    tokens: Mapped[list[QueueToken]] = relationship(back_populates="queue", order_by="QueueToken.token_number")


class QueueToken(Base):
    __tablename__ = "queue_tokens"
    __table_args__ = (UniqueConstraint("queue_id", "token_number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    queue_id: Mapped[int] = mapped_column(ForeignKey("queue_days.id", ondelete="CASCADE"), nullable=False, index=True)
    appointment_id: Mapped[int] = mapped_column(ForeignKey("appointments.id"), unique=True, nullable=False)
    token_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[TokenStatus] = mapped_column(_enum(TokenStatus, "token_status"), nullable=False, default=TokenStatus.WAITING)
    checked_in_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    called_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    checked_in_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    queue: Mapped[QueueDay] = relationship(back_populates="tokens")
    appointment: Mapped[Appointment] = relationship(back_populates="token")


# ---------------------------------------------------------------------------
# Import audit
# ---------------------------------------------------------------------------


class ImportRun(Base):
    __tablename__ = "import_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    status: Mapped[ImportStatus] = mapped_column(_enum(ImportStatus, "import_status"), nullable=False)
    source_file: Mapped[str] = mapped_column(String(500), nullable=False)
    source_sha256: Mapped[str | None] = mapped_column(String(64))
    sheet_name: Mapped[str | None] = mapped_column(String(120))
    triggered_by: Mapped[str] = mapped_column(String(80), nullable=False)
    summary_json: Mapped[str | None] = mapped_column(Text)

    warnings: Mapped[list[ImportWarning]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="ImportWarning.id"
    )


class ImportWarning(Base):
    __tablename__ = "import_warnings"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("import_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)  # WARNING | INFO
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    source_row: Mapped[int | None] = mapped_column(Integer)
    field: Mapped[str | None] = mapped_column(String(64))
    message: Mapped[str] = mapped_column(Text, nullable=False)
    raw_value: Mapped[str | None] = mapped_column(Text)

    run: Mapped[ImportRun] = relationship(back_populates="warnings")
