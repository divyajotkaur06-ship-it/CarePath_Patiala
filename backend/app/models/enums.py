from enum import StrEnum


class UserRole(StrEnum):
    PATIENT = "PATIENT"
    HOSPITAL_STAFF = "HOSPITAL_STAFF"
    ADMIN = "ADMIN"


class HospitalCategory(StrEnum):
    GOVERNMENT = "Government"
    PRIVATE = "Private"
    UNKNOWN = "Unknown"


class LinkSource(StrEnum):
    IMPORT = "IMPORT"  # derived from the source workbook
    ADMIN = "ADMIN"  # added by an administrator inside the application


class SpecialtySource(StrEnum):
    TAXONOMY = "TAXONOMY"  # canonical specialty defined in app/taxonomy
    ADMIN = "ADMIN"


class SlotStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    BOOKED = "BOOKED"
    BLOCKED = "BLOCKED"
    CANCELLED = "CANCELLED"


class AppointmentStatus(StrEnum):
    BOOKED = "BOOKED"
    CANCELLED = "CANCELLED"
    CHECKED_IN = "CHECKED_IN"  # token issued, waiting in that day's queue
    IN_CONSULTATION = "IN_CONSULTATION"  # token called by staff
    COMPLETED = "COMPLETED"
    NO_SHOW = "NO_SHOW"


ACTIVE_APPOINTMENT_STATUSES = (
    AppointmentStatus.BOOKED,
    AppointmentStatus.CHECKED_IN,
    AppointmentStatus.IN_CONSULTATION,
)


class TokenStatus(StrEnum):
    WAITING = "WAITING"
    CALLED = "CALLED"  # currently being served
    COMPLETED = "COMPLETED"
    SKIPPED = "SKIPPED"  # called but patient did not present


class ImportStatus(StrEnum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
