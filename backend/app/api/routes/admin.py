from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.api.deps import DB, AdminUser
from app.api.serializers import appointment_out
from app.core import clock
from app.core.errors import NotFoundError
from app.models import Appointment, AppointmentSlot, AppointmentStatus, Hospital, HospitalCategory, ImportRun, UserRole
from app.schemas.common import Email, PersonName
from app.schemas.domain import AppointmentOut, HospitalDetail, HospitalPage, SlotOut, SpecialtyOut, StaffQueueOut
from app.services import admin_service, hospital_service, importer, queue_service, slot_service
from app.services.booking_service import appointment_query

router = APIRouter(prefix="/admin", tags=["admin"])


class HospitalUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    category: HospitalCategory | None = None
    address: str | None = Field(default=None, max_length=1000)
    locality: str | None = Field(default=None, max_length=80)
    pincode: str | None = Field(default=None, max_length=12)
    telephone: str | None = Field(default=None, max_length=255)
    verification_source_url: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None


class SpecialtyLink(BaseModel):
    specialty_id: int


class SpecialtyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    is_bookable: bool = True


class SpecialtyUpdate(BaseModel):
    description: str | None = Field(default=None, max_length=500)
    is_bookable: bool | None = None
    is_active: bool | None = None


class UserCreate(BaseModel):
    email: Email
    full_name: PersonName
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = UserRole.HOSPITAL_STAFF
    hospital_ids: list[int] = []


class UserUpdate(BaseModel):
    full_name: PersonName | None = None
    is_active: bool | None = None
    hospital_ids: list[int] | None = None


@router.get("/overview")
def overview(_: AdminUser, db: DB) -> dict:
    return admin_service.overview(db)


# --- Hospitals --------------------------------------------------------------------------


@router.get("/hospitals", response_model=HospitalPage)
def admin_hospitals(_: AdminUser, db: DB, q: str | None = Query(default=None, max_length=100),
                    category: HospitalCategory | None = None, specialty: str | None = None,
                    page: int = Query(default=1, ge=1), page_size: int = Query(default=25, ge=1, le=100)) -> dict:
    items, total = hospital_service.search_hospitals(db, q=q, category=category, specialty=specialty, page=page,
                                                     page_size=page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/hospitals/{hospital_id}", response_model=HospitalDetail)
def admin_hospital(hospital_id: int, _: AdminUser, db: DB) -> dict:
    return hospital_service.hospital_detail(db, hospital_id, include_inactive=True)


@router.get("/hospitals/{hospital_id}/source-record")
def hospital_source_record(hospital_id: int, _: AdminUser, db: DB) -> dict:
    """Original workbook cells for provenance review."""
    hospital = db.get(Hospital, hospital_id)
    if hospital is None:
        raise NotFoundError("Hospital not found.")
    return {"source_file": hospital.source_file, "source_row": hospital.source_row,
            "category_raw": hospital.category_raw, "specialty_raw": hospital.specialty_raw,
            "verification_source_raw": hospital.verification_source_raw,
            "raw_record": hospital_service.raw_record(hospital)}


@router.patch("/hospitals/{hospital_id}", response_model=HospitalDetail)
def edit_hospital(hospital_id: int, body: HospitalUpdate, admin: AdminUser, db: DB) -> dict:
    admin_service.update_hospital(db, admin, hospital_id, body.model_dump(exclude_unset=True))
    return hospital_service.hospital_detail(db, hospital_id, include_inactive=True)


@router.post("/hospitals/{hospital_id}/specialties", status_code=status.HTTP_201_CREATED, response_model=HospitalDetail)
def link_specialty(hospital_id: int, body: SpecialtyLink, admin: AdminUser, db: DB) -> dict:
    admin_service.add_hospital_specialty(db, admin, hospital_id, body.specialty_id)
    return hospital_service.hospital_detail(db, hospital_id, include_inactive=True)


@router.delete("/hospitals/{hospital_id}/specialties/{specialty_id}", status_code=status.HTTP_204_NO_CONTENT)
def unlink_specialty(hospital_id: int, specialty_id: int, admin: AdminUser, db: DB) -> Response:
    admin_service.remove_hospital_specialty(db, admin, hospital_id, specialty_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Specialties ------------------------------------------------------------------------


@router.get("/specialties", response_model=list[SpecialtyOut])
def admin_specialties(_: AdminUser, db: DB) -> list[dict]:
    return admin_service.list_specialties(db, include_inactive=True)


@router.post("/specialties", response_model=SpecialtyOut, status_code=status.HTTP_201_CREATED)
def create_specialty(body: SpecialtyCreate, admin: AdminUser, db: DB) -> dict:
    spec = admin_service.create_specialty(db, admin, body.name.strip(), body.description, body.is_bookable)
    return next(s for s in admin_service.list_specialties(db, include_inactive=True) if s["id"] == spec.id)


@router.patch("/specialties/{specialty_id}", response_model=SpecialtyOut)
def edit_specialty(specialty_id: int, body: SpecialtyUpdate, admin: AdminUser, db: DB) -> dict:
    admin_service.update_specialty(db, admin, specialty_id, body.model_dump(exclude_unset=True))
    return next(s for s in admin_service.list_specialties(db, include_inactive=True) if s["id"] == specialty_id)


# --- Users ------------------------------------------------------------------------------


@router.get("/users")
def list_users(_: AdminUser, db: DB, role: UserRole | None = None, q: str | None = Query(default=None, max_length=100),
               page: int = Query(default=1, ge=1), page_size: int = Query(default=25, ge=1, le=100)) -> dict:
    items, total = admin_service.list_users(db, role, q, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.post("/users", status_code=status.HTTP_201_CREATED)
def create_user(body: UserCreate, admin: AdminUser, db: DB) -> dict:
    user = admin_service.create_user(db, admin, email=body.email, full_name=body.full_name, password=body.password,
                                     role=body.role, hospital_ids=body.hospital_ids)
    return admin_service.user_out(db, user)


@router.patch("/users/{user_id}")
def update_user(user_id: int, body: UserUpdate, admin: AdminUser, db: DB) -> dict:
    user = admin_service.update_user(db, admin, user_id, is_active=body.is_active, hospital_ids=body.hospital_ids,
                                     full_name=body.full_name)
    return admin_service.user_out(db, user)


# --- Import -----------------------------------------------------------------------------


@router.post("/import", status_code=status.HTTP_201_CREATED)
def rerun_import(admin: AdminUser, db: DB) -> dict:
    """Re-run the idempotent importer against the configured read-only workbook."""
    run = importer.run_import(db, triggered_by=f"admin:{admin.id}")
    return admin_service.import_run_detail(db, run.id)


@router.get("/import/runs")
def import_runs(_: AdminUser, db: DB) -> list[dict]:
    return [admin_service.import_run_brief(r) for r in db.scalars(select(ImportRun).order_by(ImportRun.id.desc()).limit(50))]


@router.get("/import/runs/{run_id}")
def import_run(run_id: int, _: AdminUser, db: DB) -> dict:
    return admin_service.import_run_detail(db, run_id)


# --- Operations oversight ------------------------------------------------------------------


@router.get("/appointments")
def admin_appointments(_: AdminUser, db: DB, hospital_id: int | None = None,
                       day: date | None = Query(default=None, alias="date"), status: AppointmentStatus | None = None,
                       page: int = Query(default=1, ge=1), page_size: int = Query(default=25, ge=1, le=100)) -> dict:
    stmt = appointment_query().join(AppointmentSlot, Appointment.slot_id == AppointmentSlot.id)
    if hospital_id:
        stmt = stmt.where(Appointment.hospital_id == hospital_id)
    if day:
        start, end = clock.local_day_bounds_utc(day)
        stmt = stmt.where(AppointmentSlot.start_at >= start, AppointmentSlot.start_at < end)
    if status:
        stmt = stmt.where(Appointment.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.with_only_columns(Appointment.id).order_by(None).subquery())) or 0
    rows = db.scalars(stmt.order_by(AppointmentSlot.start_at.desc()).offset((page - 1) * page_size).limit(page_size))
    items: list[AppointmentOut] = [appointment_out(a, include_patient=True) for a in rows]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/slots", response_model=list[SlotOut])
def admin_slots(admin: AdminUser, db: DB, hospital_id: int, date_from: date | None = None,
                date_to: date | None = None) -> list[SlotOut]:
    rows = slot_service.list_staff_slots(db, admin, hospital_id=hospital_id, date_from=date_from, date_to=date_to)
    return [SlotOut.from_model(s) for s in rows]


@router.get("/queues", response_model=list[StaffQueueOut])
def admin_queues(admin: AdminUser, db: DB, hospital_id: int, day: date | None = Query(default=None, alias="date")) -> list[dict]:
    return queue_service.list_queues(db, admin, hospital_id, day)
