from __future__ import annotations

import logging

from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.deps import DB
from app.core.logging import log_event
from app.guidance.engine import analyse
from app.guidance.llm import get_llm
from app.models import Hospital, HospitalSpecialty, Specialty
from app.schemas.guidance import GuidanceRequest, GuidanceResponse
from app.services.hospital_service import emergency_capable_hospitals, match_hospitals

router = APIRouter(prefix="/guidance", tags=["guidance"])
logger = logging.getLogger("app.guidance")


@router.post("", response_model=GuidanceResponse)
def get_guidance(body: GuidanceRequest, db: DB) -> dict:
    """Non-diagnostic specialty guidance. The symptom text is not stored or logged."""
    # Controlled taxonomy: active, bookable specialties offered by at least one active hospital.
    rows = db.execute(
        select(Specialty.slug, Specialty.name, Specialty.id)
        .join(HospitalSpecialty, HospitalSpecialty.specialty_id == Specialty.id)
        .join(Hospital, Hospital.id == HospitalSpecialty.hospital_id)
        .where(Specialty.is_active.is_(True), Specialty.is_bookable.is_(True), Hospital.is_active.is_(True))
        .group_by(Specialty.slug, Specialty.name, Specialty.id)
        .having(func.count(Hospital.id) > 0)
    ).all()
    available = {slug: name for slug, name, _ in rows}
    ids = {slug: sid for slug, _, sid in rows}

    result = analyse(body.text, available=available, llm=get_llm())
    recommendations = []
    for rec in result.recommendations:
        hospitals = match_hospitals(db, rec.slug)
        recommendations.append({
            "specialty_id": ids[rec.slug], "slug": rec.slug, "name": rec.name, "confidence": rec.confidence,
            "reason": rec.reason, "source": rec.source, "hospitals": hospitals, "hospital_count": len(hospitals),
        })
    payload = result.to_dict()
    payload["recommendations"] = recommendations
    payload["emergency_hospitals"] = emergency_capable_hospitals(db) if result.is_emergency else []

    # Minimal, non-identifying routing metadata only (no text, no user id).
    log_event(logger, "guidance.evaluated", is_emergency=result.is_emergency,
              red_flags=[f.code for f in result.red_flags], concepts=[c.code for c in result.concepts],
              top_specialty=result.recommendations[0].slug if result.recommendations else None,
              confidence=result.confidence, engine=result.engine)
    return payload
