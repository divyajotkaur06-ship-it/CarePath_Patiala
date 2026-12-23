import pytest

from app.taxonomy.normalizer import normalize_specialty_text, split_terms
from app.taxonomy.specialties import ALIAS_INDEX, CANONICAL_SPECIALTIES, RELATED_SPECIALTIES, SPECIALTY_BY_SLUG


def slugs(text):
    return set(normalize_specialty_text(text).specialties)


@pytest.mark.parametrize("text,expected", [
    ("Orthopedist", {"orthopaedics"}),
    ("orthopaedics", {"orthopaedics"}),
    ("Eye care ", {"ophthalmology"}),
    ("Ophthalmology, Cataract, Retina, Glaucoma, Cornea", {"ophthalmology"}),
    ("Ophthalmology, LASIK, Eye Care", {"ophthalmology"}),
    ("Paediatrics / Child Care", {"paediatrics"}),
    ("Pediatries , neonatology", {"paediatrics", "neonatology"}),
    ("Dentistry, Dental Implants, Oral Care", {"dentistry"}),
    ("dental", {"dentistry"}),
    ("cardiologist ,heart care ", {"cardiology"}),
    ("Cardiology, Cardiac Care", {"cardiology"}),
    ("Tuberculosis & respiratory disease care", {"pulmonology"}),
    ("chest and cough problems ", {"pulmonology"}),
    ("pulmonary medicine and more", {"pulmonology"}),
    ("Women's health / maternity services", {"obstetrics-gynaecology"}),
    ("IVF ,Gynaecologist", {"fertility-ivf", "obstetrics-gynaecology"}),
    ("internal medicine", {"general-medicine"}),
    ("Surgery and skin ", {"general-surgery", "dermatology"}),
    ("nephrology/dialysis", {"nephrology"}),
    ("Labortary service", {"laboratory-services"}),
    ("\xa0urological care,gynaecology", {"urology", "obstetrics-gynaecology"}),
    ("mother & newborn care", {"obstetrics-gynaecology", "neonatology"}),
])
def test_aliases(text, expected):
    assert slugs(text) == expected


def test_multispeciality_is_a_flag_not_a_specialty():
    result = normalize_specialty_text("multispeciality ")
    assert result.is_multispeciality and result.specialties == {}
    # A dental clinic calling itself "multispeciality dental care" is still just dentistry.
    dental = normalize_specialty_text("Dentistry, Dental Implants, Multispeciality Dental Care")
    assert not dental.is_multispeciality and set(dental.specialties) == {"dentistry"}


def test_sub_services_preserved_as_source_terms():
    result = normalize_specialty_text("Ophthalmology, Cataract, Retina, Glaucoma")
    assert result.specialties["ophthalmology"] == ["Ophthalmology", "Cataract", "Retina", "Glaucoma"]


def test_unrecognised_text_stays_controlled():
    result = normalize_specialty_text("Quantum healing, Crystal therapy")
    assert result.specialties == {}
    assert result.unmatched == ["Quantum healing", "Crystal therapy"]


def test_ambiguous_typo_is_not_fuzzy_matched():
    # "nurology" is close to both neurology and urology: refuse rather than guess.
    result = normalize_specialty_text("nurology")
    assert result.specialties == {} and result.unmatched == ["nurology"]


def test_clear_typo_is_fuzzy_matched_and_reported():
    result = normalize_specialty_text("dermatolgy")
    assert set(result.specialties) == {"dermatology"}
    assert result.fuzzy and result.fuzzy[0].alias == "dermatology"


def test_trailing_phrases_ignored():
    result = normalize_specialty_text("Prosthodontics and other dental specialties")
    assert set(result.specialties) == {"dentistry"} and result.ignored == ["other dental specialties"]


def test_split_terms():
    assert split_terms("a, b; c / d") == ["a", "b", "c", "d"]


def test_taxonomy_integrity():
    assert len({s.slug for s in CANONICAL_SPECIALTIES}) == len(CANONICAL_SPECIALTIES)
    assert all(slug_tuple for slug_tuple in ALIAS_INDEX.values())
    for slug, related in RELATED_SPECIALTIES.items():
        assert slug in SPECIALTY_BY_SLUG and all(r in SPECIALTY_BY_SLUG for r in related)
