from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.domain import HospitalSummary


class GuidanceRequest(BaseModel):
    text: str = Field(min_length=3, max_length=1000, description="Plain-language description of symptoms")

    @field_validator("text")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if len(v.strip()) < 3:
            raise ValueError("Please describe your symptoms in a few words")
        return v.strip()


class RedFlagOut(BaseModel):
    code: str
    label: str
    matched_phrase: str


class CautionOut(BaseModel):
    code: str
    message: str


class ConceptOut(BaseModel):
    code: str
    label: str
    body_system: str
    matched_phrase: str


class RecommendationOut(BaseModel):
    specialty_id: int
    slug: str
    name: str
    confidence: Literal["HIGH", "MODERATE", "LOW"]
    reason: str
    source: Literal["rules", "fallback", "llm"]
    hospitals: list[HospitalSummary]
    hospital_count: int


class EmergencyNumber(BaseModel):
    number: str
    label: str


class GuidanceResponse(BaseModel):
    is_emergency: bool
    routine_booking_allowed: bool
    red_flags: list[RedFlagOut]
    cautions: list[CautionOut]
    concepts: list[ConceptOut]
    body_systems: list[str]
    child_context: bool
    confidence: Literal["HIGH", "MODERATE", "LOW"] | None
    fallback_used: bool
    message: str
    disclaimer: str
    emergency_numbers: list[EmergencyNumber]
    emergency_hospitals: list[HospitalSummary]
    recommendations: list[RecommendationOut]
    engine: str
