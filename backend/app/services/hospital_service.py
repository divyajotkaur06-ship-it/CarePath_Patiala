"""Hospital discovery over the imported directory.

Only data-supported filters exist (name, specialty, category, pincode, locality,
address text). There is no distance, rating, fee or quality ranking: the dataset has
none of those. Match ordering is transparent: exact specialty -> configured related
specialty -> multispeciality fallback, then hospital name.
"""

from __future__ import annotations

import json

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core import clock
from app.core.errors import NotFoundError
from app.models import (
    AppointmentSlot,
    Doctor,
    DoctorSpecialty,
    Hospital,
    HospitalCategory,
    HospitalSpecialty,
    ImportRun,
    ImportStatus,
    SlotStatus,
    Specialty,
)
from app.services.importer import telephone_issues
from app.taxonomy.specialties import RELATED_SPECIALTIES

TIER_EXACT = "EXACT"
TIER_RELATED = "RELATED"
TIER_MULTISPECIALITY = "MULTISPECIALITY_FALLBACK"

TIER_LABELS = {
    TIER_EXACT: "Lists this department",
    TIER_RELATED: "Lists a closely related department",
    TIER_MULTISPECIALITY: "Multispeciality hospital; this department is not listed in the directory, so call to confirm",
}

# Import notes that are useful for a patient to see on a hospital page.
PATIENT_VISIBLE_NOTE_CODES = {
    "MISSING_ADDRESS", "PHONE_LEADING_ZERO_POSSIBLY_LOST", "UNUSUAL_PHONE_FORMAT", "PINCODE_ADDRESS_MISMATCH",
    "SHARED_TELEPHONE", "MISSING_SPECIALTY", "BROAD_SPECIALTY_ONLY", "INVALID_CATEGORY",
}


def _like(term: str) -> str:
    escaped = term.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def available_slot_counts(db: Session, hospital_ids: list[int] | None = None,
                          specialty_id: int | None = None) -> dict[int, int]:
    now = clock.now_utc()
    stmt = (
        select(AppointmentSlot.hospital_id, func.count(AppointmentSlot.id))
        .where(AppointmentSlot.status == SlotStatus.AVAILABLE, AppointmentSlot.start_at > now)
        .group_by(AppointmentSlot.hospital_id)
    )
    if hospital_ids is not None:
        stmt = stmt.where(AppointmentSlot.hospital_id.in_(hospital_ids))
    if specialty_id is not None:
        stmt = stmt.where(AppointmentSlot.specialty_id == specialty_id)
    return {hid: count for hid, count in db.execute(stmt)}


TELEPHONE_NOTE = (
    "This number may be incomplete in the source directory (for example a missing leading 0). "
    "Please check it before relying on it."
)


def telephone_note(hospital: Hospital) -> str | None:
    """Flag directory numbers that failed the importer's plausibility checks (shown as text, not a call link)."""
    if not hospital.telephone:
        return None
    raw_type = None
    if hospital.raw_record:
        cell = json.loads(hospital.raw_record).get("Telephone")
        raw_type = cell.get("type") if isinstance(cell, dict) else None
    return TELEPHONE_NOTE if telephone_issues(hospital.telephone, raw_type in ("int", "float")) else None


def summarize(hospital: Hospital, slot_count: int = 0, tier: str | None = None) -> dict:
    specialties = sorted(
        ({"id": link.specialty.id, "slug": link.specialty.slug, "name": link.specialty.name}
         for link in hospital.specialty_links if link.specialty.is_active),
        key=lambda s: s["name"],
    )
    return {
        "id": hospital.id,
        "name": hospital.name,
        "category": hospital.category.value,
        "address": hospital.address,
        "locality": hospital.locality,
        "pincode": hospital.pincode,
        "telephone": hospital.telephone,
        "telephone_note": telephone_note(hospital),
        "verification_source_url": hospital.verification_source_url,
        "is_multispeciality": hospital.is_multispeciality,
        "specialties": specialties,
        "available_slot_count": slot_count,
        "match_tier": tier,
        "match_tier_label": TIER_LABELS.get(tier) if tier else None,
    }


def _base_query():
    return (
        select(Hospital)
        .where(Hospital.is_active.is_(True))
        .options(selectinload(Hospital.specialty_links).selectinload(HospitalSpecialty.specialty))
    )


def _has_specialty(slugs: list[str]):
    return Hospital.specialty_links.any(
        HospitalSpecialty.specialty.has(and_(Specialty.slug.in_(slugs), Specialty.is_active.is_(True)))
    )


def search_hospitals(
    db: Session,
    *,
    q: str | None = None,
    specialty: str | None = None,
    category: HospitalCategory | None = None,
    pincode: str | None = None,
    locality: str | None = None,
    has_slots: bool = False,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict], int]:
    stmt = _base_query()
    if q and q.strip():
        pattern = _like(q.strip())
        stmt = stmt.where(or_(
            func.lower(Hospital.name).like(pattern, escape="\\"),
            func.lower(func.coalesce(Hospital.address, "")).like(pattern, escape="\\"),
        ))
    if specialty:
        stmt = stmt.where(_has_specialty([specialty]))
    if category:
        stmt = stmt.where(Hospital.category == category)
    if pincode and pincode.strip():
        stmt = stmt.where(Hospital.pincode == pincode.strip())
    if locality and locality.strip():
        stmt = stmt.where(func.lower(Hospital.locality) == locality.strip().lower())
    if has_slots:
        now = clock.now_utc()
        stmt = stmt.where(select(AppointmentSlot.id).where(
            AppointmentSlot.hospital_id == Hospital.id,
            AppointmentSlot.status == SlotStatus.AVAILABLE,
            AppointmentSlot.start_at > now,
        ).exists())

    total = db.scalar(select(func.count()).select_from(stmt.with_only_columns(Hospital.id).order_by(None).subquery()))
    rows = list(db.scalars(stmt.order_by(func.lower(Hospital.name), Hospital.id)
                           .offset((page - 1) * page_size).limit(page_size)))
    counts = available_slot_counts(db, [h.id for h in rows])
    return [summarize(h, counts.get(h.id, 0)) for h in rows], total or 0


def match_hospitals(db: Session, specialty_slug: str, category: HospitalCategory | None = None,
                    limit_per_tier: int | None = None) -> list[dict]:
    """Tiered, deterministic hospital matches for a recommended specialty."""
    spec = db.scalar(select(Specialty).where(Specialty.slug == specialty_slug))
    if spec is None:
        return []
    stmt = _base_query()
    if category:
        stmt = stmt.where(Hospital.category == category)
    hospitals = list(db.scalars(stmt.order_by(func.lower(Hospital.name), Hospital.id)))
    related = set(RELATED_SPECIALTIES.get(specialty_slug, ()))
    tiers: dict[str, list[Hospital]] = {TIER_EXACT: [], TIER_RELATED: [], TIER_MULTISPECIALITY: []}
    for h in hospitals:
        slugs = {link.specialty.slug for link in h.specialty_links if link.specialty.is_active}
        if specialty_slug in slugs:
            tiers[TIER_EXACT].append(h)
        elif slugs & related:
            tiers[TIER_RELATED].append(h)
        elif h.is_multispeciality:
            tiers[TIER_MULTISPECIALITY].append(h)
    ordered = [(tier, h) for tier in (TIER_EXACT, TIER_RELATED, TIER_MULTISPECIALITY)
               for h in (tiers[tier][:limit_per_tier] if limit_per_tier else tiers[tier])]
    counts = available_slot_counts(db, [h.id for _, h in ordered], specialty_id=spec.id)
    return [summarize(h, counts.get(h.id, 0), tier) for tier, h in ordered]


def emergency_capable_hospitals(db: Session) -> list[dict]:
    """Hospitals whose directory entry lists emergency/trauma services (secondary info in emergencies)."""
    stmt = _base_query().where(_has_specialty(["emergency-trauma"])).order_by(func.lower(Hospital.name))
    return [summarize(h) for h in db.scalars(stmt)]


def _latest_import_notes(db: Session, hospital: Hospital) -> list[dict]:
    if hospital.source_row is None:
        return []
    run = db.scalar(select(ImportRun).where(ImportRun.status == ImportStatus.SUCCESS)
                    .order_by(ImportRun.id.desc()).limit(1))
    if run is None:
        return []
    return [
        {"code": w.code, "message": w.message}
        for w in run.warnings
        if w.source_row == hospital.source_row and w.code in PATIENT_VISIBLE_NOTE_CODES
    ]


def hospital_detail(db: Session, hospital_id: int, include_inactive: bool = False) -> dict:
    hospital = db.scalar(
        select(Hospital).where(Hospital.id == hospital_id)
        .options(selectinload(Hospital.specialty_links).selectinload(HospitalSpecialty.specialty))
    )
    if hospital is None or (not hospital.is_active and not include_inactive):
        raise NotFoundError("Hospital not found.")
    now = clock.now_utc()
    slot_stats = {
        spec_id: (count, first)
        for spec_id, count, first in db.execute(
            select(AppointmentSlot.specialty_id, func.count(AppointmentSlot.id), func.min(AppointmentSlot.start_at))
            .where(AppointmentSlot.hospital_id == hospital.id, AppointmentSlot.status == SlotStatus.AVAILABLE,
                   AppointmentSlot.start_at > now)
            .group_by(AppointmentSlot.specialty_id)
        )
    }
    doctors = list(db.scalars(
        select(Doctor).where(Doctor.hospital_id == hospital.id, Doctor.is_active.is_(True))
        .options(selectinload(Doctor.specialty_links).selectinload(DoctorSpecialty.specialty))
        .order_by(Doctor.full_name)
    ))
    specialties = []
    for link in sorted(hospital.specialty_links, key=lambda l: l.specialty.name):
        if not link.specialty.is_active:
            continue
        count, first_dt = slot_stats.get(link.specialty_id, (0, None))
        specialties.append({
            "id": link.specialty.id,
            "slug": link.specialty.slug,
            "name": link.specialty.name,
            "is_bookable": link.specialty.is_bookable,
            "link_source": link.source.value,
            "source_terms": link.source_terms,
            "available_slot_count": count,
            "next_available_at": first_dt,
        })
    detail = summarize(hospital, sum(c for c, _ in slot_stats.values()))
    detail.update({
        "district": hospital.district,
        "state": hospital.state,
        "specialty_raw": hospital.specialty_raw,
        "departments": specialties,
        "doctors": [
            {"id": d.id, "full_name": d.full_name, "qualification": d.qualification,
             "specialties": [{"id": l.specialty.id, "slug": l.specialty.slug, "name": l.specialty.name}
                             for l in d.specialty_links]}
            for d in doctors
        ],
        "source_file": hospital.source_file,
        "source_row": hospital.source_row,
        "imported_at": hospital.imported_at,
        "manually_edited_at": hospital.manually_edited_at,
        "data_notes": _latest_import_notes(db, hospital),
        "is_active": hospital.is_active,
    })
    return detail


def facets(db: Session) -> dict:
    active = Hospital.is_active.is_(True)
    categories = {c.value: 0 for c in HospitalCategory}
    for category, count in db.execute(select(Hospital.category, func.count()).where(active).group_by(Hospital.category)):
        categories[category.value] = count
    localities = [
        {"value": loc, "count": count}
        for loc, count in db.execute(select(Hospital.locality, func.count()).where(active, Hospital.locality.is_not(None))
                                     .group_by(Hospital.locality).order_by(Hospital.locality))
    ]
    pincodes = [
        {"value": pin, "count": count}
        for pin, count in db.execute(select(Hospital.pincode, func.count()).where(active, Hospital.pincode.is_not(None))
                                     .group_by(Hospital.pincode).order_by(Hospital.pincode))
    ]
    return {"categories": categories, "localities": localities, "pincodes": pincodes,
            "total": sum(categories.values())}


def raw_record(hospital: Hospital) -> dict | None:
    return json.loads(hospital.raw_record) if hospital.raw_record else None
