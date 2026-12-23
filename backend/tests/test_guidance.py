"""Guidance engine safety tests.

Key properties:
* red-flag screening runs first; emergencies never produce routine recommendations;
* every recommended specialty is in the controlled taxonomy;
* uncertainty falls back to General Medicine instead of pretending certainty;
* no output text diagnoses.
"""

import re

import pytest

from app.guidance.engine import analyse
from app.guidance.llm import parse_llm_json
from app.guidance.text import is_negated, normalize
from app.taxonomy.specialties import SPECIALTY_BY_SLUG

EMERGENCY_TEXTS = [
    "I can't breathe properly",
    "severe difficulty breathing since an hour",
    "my father is gasping for air",
    "his lips are turning blue",
    "I have severe chest pain",
    "crushing chest pressure and sweating",
    "pain spreading to my left arm and jaw",
    "my mother fainted and is unconscious",
    "he collapsed and is not responding",
    "there is heavy bleeding from a cut that will not stop",
    "vomiting blood this morning",
    "my son had a seizure",
    "she is having fits",
    "face is drooping and speech is slurred",
    "sudden weakness on one side of my body",
    "worst headache of my life",
    "throat swelling after eating peanuts",
    "allergic reaction and I have difficulty breathing",
    "road accident, head injury",
    "fell from the roof",
    "I want to kill myself",
    "I have been having suicidal thoughts",
    "my child swallowed rat poison",
    "snake bite on the leg",
    "I am 7 months pregnant and bleeding",
    "unbearable abdominal pain",
    "high fever and stiff neck",
    "my 2 week old baby has a fever",
    "baby is floppy and not feeding",
    "I think I have heat stroke",
    "no fever, chest pain since morning",  # negation must not leak across clauses
]

NON_EMERGENCY_TEXTS = [
    "I have knee pain that becomes worse when I walk.",
    "stabbing pain in my lower back",
    "I had a stroke two years ago and need a follow up",
    "I have allergy and sore throat",
    "I have food poisoning with loose motions",
    "no chest pain, but my knee hurts",
    "itchy rash on my arms",
    "toothache for three days",
]


@pytest.mark.parametrize("text", EMERGENCY_TEXTS)
def test_emergency_red_flags_bypass_routine_routing(text):
    result = analyse(text)
    assert result.is_emergency, text
    assert result.routine_booking_allowed is False
    assert result.recommendations == []  # routine booking path not produced
    assert result.red_flags
    assert any(n["number"] == "112" for n in result.emergency_numbers)
    assert "not wait for a routine appointment" in result.message


@pytest.mark.parametrize("text", NON_EMERGENCY_TEXTS)
def test_non_emergency_texts_are_routed(text):
    result = analyse(text)
    assert not result.is_emergency, (text, result.red_flags)
    assert result.routine_booking_allowed
    assert result.recommendations


def test_self_harm_includes_mental_health_helpline():
    result = analyse("I keep thinking I want to die")
    assert result.is_emergency
    assert any(n["number"] == "14416" for n in result.emergency_numbers)


def test_red_flags_run_before_concepts_even_with_routine_words():
    result = analyse("I have knee pain and also crushing chest pain")
    assert result.is_emergency and result.recommendations == [] and result.concepts == []


def test_routine_knee_pain_routes_to_orthopaedics_high():
    result = analyse("I have knee pain that becomes worse when I walk.")
    assert result.recommendations[0].slug == "orthopaedics"
    assert result.confidence == "HIGH"
    assert "Bones, joints & muscles" in result.body_systems
    assert any(c.code == "joint_pain" for c in result.concepts)


@pytest.mark.parametrize("text,slug", [
    ("itchy rash and dandruff", "dermatology"),
    ("blurred vision and red eyes", "ophthalmology"),
    ("ear pain with discharge", "ent"),
    ("burning urination and frequent urination", "urology"),
    ("acidity and bloating after meals", "gastroenterology"),
    ("toothache and bleeding gums", "dentistry"),
    ("irregular periods", "obstetrics-gynaecology"),
    ("numbness and tingling in my feet", "neurology"),
    ("persistent cough for three weeks with phlegm", "pulmonology"),
    ("palpitations at night", "cardiology"),
    ("anxiety and trouble sleeping", "psychiatry-mental-health"),
    ("my 6 year old has fever and cough", "paediatrics"),
])
def test_routine_routing(text, slug):
    result = analyse(text)
    assert not result.is_emergency
    assert result.recommendations[0].slug == slug, [r.slug for r in result.recommendations]


def test_ambiguous_symptoms_show_limited_options_with_uncertainty():
    result = analyse("knee pain and toothache")
    assert result.confidence == "MODERATE"
    assert {r.slug for r in result.recommendations} == {"orthopaedics", "dentistry"}
    assert len(result.recommendations) <= 4
    assert "more than one area" in result.message


def test_weak_evidence_is_low_with_general_medicine():
    result = analyse("I have a headache")
    assert result.confidence == "LOW"
    assert "general-medicine" in [r.slug for r in result.recommendations]


def test_unmatched_text_falls_back_to_general_medicine():
    result = analyse("I just feel generally unwell and not myself")
    assert result.confidence == "LOW"
    assert result.fallback_used
    assert [r.slug for r in result.recommendations] == ["general-medicine"]
    assert result.recommendations[0].source == "fallback"


def test_child_context_uses_paediatrics_not_adult_general_medicine():
    result = analyse("my 4 year old daughter has fever")
    assert result.child_context
    assert result.recommendations[0].slug == "paediatrics"
    assert "general-medicine" not in [r.slug for r in result.recommendations]
    assert any(n.code == "CHILD_FEVER" for n in result.cautions)


def test_caution_note_for_breathlessness_without_emergency():
    result = analyse("shortness of breath when climbing stairs")
    assert not result.is_emergency
    assert any(n.code == "BREATHLESSNESS" for n in result.cautions)
    assert result.recommendations[0].slug == "pulmonology"


ALL_INPUTS = EMERGENCY_TEXTS + NON_EMERGENCY_TEXTS + [
    "cough", "dizzy", "back pain", "piles", "kidney stone", "I want to see a cardiologist", "hair fall",
    "pregnancy check up", "trying to conceive", "breast lump", "diabetes", "ayurvedic treatment", "", "???",
]


@pytest.mark.parametrize("text", ALL_INPUTS)
def test_output_specialties_are_in_controlled_taxonomy(text):
    result = analyse(text or "n/a")
    for rec in result.recommendations:
        assert rec.slug in SPECIALTY_BY_SLUG
        assert SPECIALTY_BY_SLUG[rec.slug].is_bookable


def test_recommendations_limited_to_available_specialties():
    result = analyse("my 4 year old has an earache", available={"general-medicine": "General Medicine", "ent": "ENT"})
    assert {r.slug for r in result.recommendations} <= {"general-medicine", "ent"}


_DIAGNOSTIC = re.compile(r"\byou (?:have|definitely|are suffering)|\bdiagnosed with\b|\byour diagnosis\b|%", re.I)


@pytest.mark.parametrize("text", ALL_INPUTS)
def test_no_diagnostic_language(text):
    result = analyse(text or "n/a")
    for piece in [result.message, *(r.reason for r in result.recommendations), *(c.label for c in result.concepts)]:
        assert not _DIAGNOSTIC.search(piece), piece
    assert "not a diagnosis" in result.disclaimer


def test_negation_is_clause_scoped():
    t = normalize("no fever, chest pain since morning")
    assert not is_negated(t, t.index("chest"))
    t = normalize("no chest pain")
    assert is_negated(t, t.index("chest"))
    t = normalize("I don't have chest pain but I can't breathe")
    assert is_negated(t, t.index("chest")) and not is_negated(t, t.index("cannot"))


# --- Optional LLM adapter ----------------------------------------------------------------


class FakeLLM:
    name = "fake"

    def __init__(self, slugs):
        self.slugs = slugs
        self.calls = 0

    def suggest(self, text, allowed):
        self.calls += 1
        return self.slugs


def test_llm_output_is_validated_against_taxonomy():
    llm = FakeLLM(["made-up-specialty", "neurology", "emergency-trauma"])
    result = analyse("I feel generally unwell", llm=llm)
    slugs = [r.slug for r in result.recommendations]
    assert "made-up-specialty" not in slugs and "emergency-trauma" not in slugs
    assert "neurology" in slugs
    assert all(r.confidence in ("LOW", "MODERATE") for r in result.recommendations if r.source == "llm")


def test_llm_never_consulted_for_emergencies_or_confident_rules():
    llm = FakeLLM(["dermatology"])
    assert analyse("crushing chest pain", llm=llm).is_emergency
    analyse("knee pain when walking", llm=llm)
    assert llm.calls == 0


def test_parse_llm_json_strict():
    allowed = {"ent", "neurology"}
    assert parse_llm_json('{"specialty_slugs": ["ent", "cardiology", "ent"]}', allowed) == ["ent"]
    assert parse_llm_json("not json", allowed) == []
    assert parse_llm_json('{"specialty_slugs": "ent"}', allowed) == []
    assert parse_llm_json('["ent"]', allowed) == []


# --- API ---------------------------------------------------------------------------------


def test_guidance_api_routine_returns_real_hospitals(client):
    r = client.post("/api/v1/guidance", json={"text": "I have knee pain that becomes worse when I walk."})
    assert r.status_code == 200
    body = r.json()
    assert body["is_emergency"] is False and body["routine_booking_allowed"] is True
    top = body["recommendations"][0]
    assert top["slug"] == "orthopaedics" and top["confidence"] == "HIGH"
    names = [h["name"] for h in top["hospitals"]]
    assert "Singla Hospital" in names and "Park Hospital, Patiala" in names
    tiers = [h["match_tier"] for h in top["hospitals"]]
    assert tiers == sorted(tiers, key=["EXACT", "RELATED", "MULTISPECIALITY_FALLBACK"].index)
    for h in top["hospitals"]:
        assert not {"rating", "fee", "distance", "reviews"} & set(h)


def test_guidance_api_emergency_has_no_routine_path(client):
    r = client.post("/api/v1/guidance", json={"text": "severe chest pain and sweating"})
    body = r.json()
    assert r.status_code == 200
    assert body["is_emergency"] is True and body["routine_booking_allowed"] is False
    assert body["recommendations"] == []
    assert body["emergency_hospitals"], "hospitals listing emergency services are shown as secondary info"
    assert all(any(s["slug"] == "emergency-trauma" for s in h["specialties"]) for h in body["emergency_hospitals"])


def test_guidance_api_validation(client):
    assert client.post("/api/v1/guidance", json={"text": "  "}).status_code == 422
    assert client.post("/api/v1/guidance", json={"text": "x" * 1001}).status_code == 422
