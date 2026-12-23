from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.deps import DB
from app.models import HospitalCategory
from app.schemas.domain import HospitalDetail, HospitalFacets, HospitalPage, HospitalSummary, SpecialtyOut
from app.services import admin_service, hospital_service

router = APIRouter(tags=["directory"])


@router.get("/specialties", response_model=list[SpecialtyOut])
def list_specialties(db: DB, bookable_only: bool = False) -> list[dict]:
    return admin_service.list_specialties(db, bookable_only=bookable_only)


@router.get("/hospitals", response_model=HospitalPage)
def search_hospitals(
    db: DB,
    q: str | None = Query(default=None, max_length=100, description="Name or address text"),
    specialty: str | None = Query(default=None, max_length=64, description="Canonical specialty slug"),
    category: HospitalCategory | None = None,
    pincode: str | None = Query(default=None, max_length=12),
    locality: str | None = Query(default=None, max_length=80),
    has_slots: bool = False,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict:
    items, total = hospital_service.search_hospitals(
        db, q=q, specialty=specialty, category=category, pincode=pincode, locality=locality,
        has_slots=has_slots, page=page, page_size=page_size,
    )
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/hospitals/facets", response_model=HospitalFacets)
def hospital_facets(db: DB) -> dict:
    return hospital_service.facets(db)


@router.get("/hospitals/match", response_model=list[HospitalSummary])
def match(db: DB, specialty: str = Query(max_length=64), category: HospitalCategory | None = None) -> list[dict]:
    """Tiered matches: exact department, related department, then multispeciality fallback."""
    return hospital_service.match_hospitals(db, specialty, category)


@router.get("/hospitals/{hospital_id}", response_model=HospitalDetail)
def hospital_detail(hospital_id: int, db: DB) -> dict:
    return hospital_service.hospital_detail(db, hospital_id)
