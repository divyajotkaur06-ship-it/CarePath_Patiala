"""Controlled, non-diagnostic specialty guidance.

Pipeline (order is a safety property):
  1. normalise text
  2. deterministic red-flag screen  -> if triggered, STOP: emergency guidance only
  3. symptom concept matching + explicit clinician requests
  4. child-context adjustment (General Medicine -> Paediatrics)
  5. restrict to the controlled taxonomy of specialties that exist and are bookable
  6. bounded confidence (HIGH / MODERATE / LOW) with General Medicine fallback
  7. optional LLM suggestion (only when rules are LOW; output validated against taxonomy)

The engine never names a disease and never returns probabilities.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from typing import Literal

from app.guidance import red_flags as rf
from app.guidance.concepts import CHILD_PATTERNS, CONCEPTS, EXPLICIT_REQUESTS, NEWBORN_PATTERNS
from app.guidance.llm import GuidanceLLM
from app.guidance.text import MAX_INPUT_CHARS, find_first, normalize
from app.taxonomy.specialties import SPECIALTY_BY_SLUG

Confidence = Literal["HIGH", "MODERATE", "LOW"]

ENGINE_VERSION = "rules-v1"
FALLBACK_SLUG = "general-medicine"
GENERALIST_SLUGS = ("general-medicine", "paediatrics")
MAX_RECOMMENDATIONS = 3
STRONG_SCORE = 3.0

DISCLAIMER = (
    "This is navigation guidance to help you choose which type of department to consult. It is not a diagnosis "
    "and does not replace assessment by a qualified clinician. If symptoms are severe, sudden or getting worse, "
    "seek urgent medical care or call 112."
)


@dataclass
class RedFlagHit:
    code: str
    label: str
    matched_phrase: str


@dataclass
class CautionNote:
    code: str
    message: str


@dataclass
class ConceptHit:
    code: str
    label: str
    body_system: str
    matched_phrase: str


@dataclass
class Recommendation:
    slug: str
    name: str
    confidence: Confidence
    reason: str
    source: Literal["rules", "fallback", "llm"] = "rules"


@dataclass
class GuidanceResult:
    is_emergency: bool
    routine_booking_allowed: bool
    red_flags: list[RedFlagHit] = field(default_factory=list)
    cautions: list[CautionNote] = field(default_factory=list)
    concepts: list[ConceptHit] = field(default_factory=list)
    body_systems: list[str] = field(default_factory=list)
    child_context: bool = False
    recommendations: list[Recommendation] = field(default_factory=list)
    confidence: Confidence | None = None
    fallback_used: bool = False
    message: str = ""
    disclaimer: str = DISCLAIMER
    emergency_numbers: list[dict] = field(default_factory=list)
    engine: str = ENGINE_VERSION

    def to_dict(self) -> dict:
        return asdict(self)


def screen_red_flags(norm: str) -> list[RedFlagHit]:
    hits: list[RedFlagHit] = []
    for rule in rf.RED_FLAG_RULES:
        match = find_first(norm, rule.any_of) if rule.any_of else None
        if match is None and rule.all_of:
            group_matches = [find_first(norm, group) for group in rule.all_of]
            if all(group_matches):
                match = group_matches[-1]
        if match is not None:
            hits.append(RedFlagHit(rule.code, rule.label, match.phrase))
    return hits


def _cautions(norm: str) -> list[CautionNote]:
    notes = []
    for code, message, patterns in rf.CAUTION_RULES:
        if find_first(norm, patterns):
            notes.append(CautionNote(code, message))
    return notes


def _name(slug: str, names: dict[str, str] | None) -> str:
    if names and slug in names:
        return names[slug]
    spec = SPECIALTY_BY_SLUG.get(slug)
    return spec.name if spec else slug


def analyse(
    text: str,
    available: dict[str, str] | None = None,
    llm: GuidanceLLM | None = None,
) -> GuidanceResult:
    """Run the guidance pipeline.

    `available` maps slug -> display name for specialties that exist in the database
    and are bookable. Only these may be recommended. None means "whole taxonomy".
    """
    if available is None:
        available = {s.slug: s.name for s in SPECIALTY_BY_SLUG.values() if s.is_bookable}
    norm = normalize(text[:MAX_INPUT_CHARS])

    # 1-2. Emergency screen FIRST. Nothing below runs if it triggers.
    flags = screen_red_flags(norm)
    if flags:
        numbers = list(rf.EMERGENCY_NUMBERS)
        if any(f.code == "SELF_HARM_RISK" for f in flags):
            numbers.append(rf.SELF_HARM_SUPPORT)
        return GuidanceResult(
            is_emergency=True,
            routine_booking_allowed=False,
            red_flags=flags,
            message=rf.EMERGENCY_ADVICE,
            emergency_numbers=numbers,
        )

    result = GuidanceResult(is_emergency=False, routine_booking_allowed=True, cautions=_cautions(norm))

    # 3. Concepts
    scores: dict[str, float] = defaultdict(float)
    evidence: dict[str, list[str]] = defaultdict(list)
    for concept in CONCEPTS:
        match = find_first(norm, concept.patterns)
        if not match:
            continue
        result.concepts.append(ConceptHit(concept.code, concept.label, concept.body_system, match.phrase))
        if concept.body_system not in result.body_systems:
            result.body_systems.append(concept.body_system)
        for slug, weight in concept.weights.items():
            scores[slug] += weight
            evidence[slug].append(concept.label.lower())
    for pattern, slug in EXPLICIT_REQUESTS:
        match = find_first(norm, (pattern,))
        if match:
            scores[slug] += 3
            evidence[slug].append(f"you asked for a {match.phrase}")
            result.concepts.append(ConceptHit("explicit_request", f"Requested: {_name(slug, available)}",
                                              SPECIALTY_BY_SLUG[slug].body_system, match.phrase))

    # 4. Child context: children are routed to Paediatrics instead of adult General Medicine.
    if any(re.search(p, norm) for p in CHILD_PATTERNS):
        result.child_context = True
        transferred = scores.pop("general-medicine", 0.0)
        evidence.pop("general-medicine", None)
        scores["paediatrics"] += transferred + 3
        evidence["paediatrics"].append("the description is about a child")
        if any(re.search(p, norm) for p in NEWBORN_PATTERNS):
            scores["neonatology"] += 3
            evidence["neonatology"].append("the description is about a newborn")
        if "Child health" not in result.body_systems:
            result.body_systems.append("Child health")
        if any(c.code == "fever" for c in result.concepts) and all(n.code != "CHILD_FEVER" for n in result.cautions):
            code, message, _ = next(c for c in rf.CAUTION_RULES if c[0] == "CHILD_FEVER")
            result.cautions.append(CautionNote(code, message))

    # 5. Controlled taxonomy only.
    candidates = sorted(
        ((slug, score) for slug, score in scores.items() if slug in available and score > 0),
        key=lambda kv: (-kv[1], 0 if kv[0] in GENERALIST_SLUGS else 1, kv[0]),
    )
    symptom_concepts = [c for c in result.concepts if c.code != "explicit_request"]

    # 6. Confidence policy.
    if not candidates:
        result.confidence = "LOW"
        result.fallback_used = True
        if FALLBACK_SLUG in available:
            result.recommendations.append(Recommendation(
                FALLBACK_SLUG, _name(FALLBACK_SLUG, available), "LOW",
                "No specific department could be matched confidently, so a general clinical assessment is suggested.",
                source="fallback",
            ))
        if result.body_systems == []:
            result.body_systems.append("General / whole body")
    else:
        top_slug, top_score = candidates[0]
        second_score = candidates[1][1] if len(candidates) > 1 else 0.0
        if top_score >= STRONG_SCORE and second_score <= top_score * 0.5:
            overall: Confidence = "HIGH"
        elif top_score >= STRONG_SCORE:
            overall = "MODERATE"
        else:
            overall = "LOW"
        if overall == "HIGH" and not symptom_concepts:
            overall = "MODERATE"  # only an explicit request / child context, no symptom detail
        result.confidence = overall
        chosen = [(s, sc) for s, sc in candidates if sc >= top_score * 0.5][:MAX_RECOMMENDATIONS]
        for idx, (slug, score) in enumerate(chosen):
            conf: Confidence = overall if idx == 0 else ("MODERATE" if score >= STRONG_SCORE else "LOW")
            reason = "Matched: " + "; ".join(dict.fromkeys(evidence[slug])) + "."
            result.recommendations.append(Recommendation(slug, _name(slug, available), conf, reason))
        generalist = "paediatrics" if result.child_context else FALLBACK_SLUG
        if overall == "LOW" and generalist in available and all(r.slug != generalist for r in result.recommendations):
            result.fallback_used = True
            result.recommendations.append(Recommendation(
                generalist, _name(generalist, available), "LOW",
                "Evidence is limited, so a general clinical assessment is also a reasonable starting point.",
                source="fallback",
            ))

    # 7. Optional LLM (never overrides emergency, never outside the taxonomy, never above MODERATE).
    if llm is not None and result.confidence == "LOW":
        suggested = llm.suggest(text[:MAX_INPUT_CHARS], sorted(available.items()))
        valid = [s for s in suggested if s in available and all(r.slug != s for r in result.recommendations)]
        for slug in valid[:2]:
            result.recommendations.append(Recommendation(
                slug, _name(slug, available), "LOW",
                "Suggested by the optional language-model assistant (validated against the specialty list).",
                source="llm",
            ))
        if valid:
            result.engine = f"{ENGINE_VERSION}+llm:{llm.name}"
        result.recommendations = result.recommendations[:MAX_RECOMMENDATIONS + 1]

    result.message = _message(result)
    return result


def _message(result: GuidanceResult) -> str:
    recs = result.recommendations
    if not recs:
        return ("We could not match your description to a department in the directory. Please contact a hospital "
                "for a general clinical assessment.")
    names = [r.name for r in recs]
    if result.confidence == "HIGH":
        return (f"Based on the symptoms you described, an assessment in {names[0]} may be appropriate. "
                "A clinician will decide what care you need.")
    if result.confidence == "MODERATE":
        if len(names) == 1:
            return (f"Based on what you described, {names[0]} may be an appropriate department to consult. "
                    "A clinician will decide what care you need.")
        return (f"Your description relates to more than one area. {', '.join(names[:-1])} or {names[-1]} may be "
                "appropriate; the hospital or a clinician can advise which is best.")
    if result.fallback_used and len(recs) == 1:
        return ("We could not confidently match your description to a specific department. A General Medicine "
                "consultation is a sensible starting point for a general clinical assessment.")
    return (f"Your description gives limited detail. {', '.join(names[:-1]) + ' or ' if len(names) > 1 else ''}"
            f"{names[-1]} may be appropriate. If unsure, start with a general clinical assessment.")
