"""Canonical specialty taxonomy and alias configuration.

This list was derived from the terms that actually occur in the
"Specialist / Major Specialties" column of Patiala_Hospitals_Verified.xlsx
(see docs/DATASET_AUDIT.md). Every alias maps a workbook phrase to one or more
canonical specialties. Aliases are matched on the whole normalised term, never on
substrings, so e.g. "Multispeciality Dental Care" maps to Dentistry and does NOT set
the hospital-level multispeciality flag.

To change routing behaviour, edit this file and re-run the importer; the unit tests
in tests/test_specialty_normalizer.py pin the important mappings.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class CanonicalSpecialty:
    slug: str
    name: str
    body_system: str
    description: str
    aliases: tuple[str, ...] = field(default_factory=tuple)
    # False for services a patient should not book as a routine OPD appointment.
    is_bookable: bool = True


CANONICAL_SPECIALTIES: tuple[CanonicalSpecialty, ...] = (
    CanonicalSpecialty(
        "general-medicine", "General Medicine", "General / whole body",
        "General clinical assessment by a physician (internal medicine).",
        ("general medicine", "internal medicine", "general healthcare", "general care", "general hospital", "general",
         "physician", "general physician"),
    ),
    CanonicalSpecialty(
        "general-surgery", "General Surgery", "General / whole body",
        "Surgical assessment including laparoscopic and proctology services.",
        ("general surgery", "surgery", "laparoscopic surgery", "proctology", "surgeon", "general surgeon"),
    ),
    CanonicalSpecialty(
        "cardiology", "Cardiology", "Heart & circulation",
        "Heart and blood-vessel conditions (non-emergency outpatient care).",
        ("cardiology", "interventional cardiology", "non-invasive cardiology", "cardiac care", "cardiologist",
         "heart care", "heart specialist", "heart doctor"),
    ),
    CanonicalSpecialty(
        "cardiothoracic-vascular-surgery", "Cardiothoracic & Vascular Surgery", "Heart & circulation",
        "Surgery of the heart, chest and blood vessels.",
        ("cardiothoracic & vascular surgery", "cardiothoracic and vascular surgery", "cardiothoracic surgery",
         "vascular surgery"),
    ),
    CanonicalSpecialty(
        "orthopaedics", "Orthopaedics", "Bones, joints & muscles",
        "Bones, joints, ligaments and musculoskeletal injuries.",
        ("orthopaedics", "orthopedics", "orthopaedic", "orthopedic", "orthopedist", "orthopaedist", "ortho",
         "bone doctor", "bone specialist"),
    ),
    CanonicalSpecialty(
        "paediatrics", "Paediatrics", "Child health",
        "Health care for infants, children and adolescents.",
        ("paediatrics", "pediatrics", "pediatries", "paediatric", "pediatric", "child care", "picu",
         "paediatrician", "pediatrician", "child specialist", "children's doctor"),
    ),
    CanonicalSpecialty(
        "neonatology", "Neonatology", "Child health",
        "Care of newborn and premature babies, including NICU services.",
        ("neonatology", "neonatal care", "nicu", "newborn care", "premature baby care", "neonatologist"),
    ),
    CanonicalSpecialty(
        "obstetrics-gynaecology", "Obstetrics & Gynaecology", "Women's health",
        "Pregnancy, childbirth and women's reproductive health.",
        ("obstetrics & gynaecology", "obstetrics and gynaecology", "obstetrics", "gynaecology", "gynecology",
         "gynaecologist", "gynecologist", "women's health", "womens health", "maternity", "maternity services",
         "obs & gynae", "gynae"),
    ),
    CanonicalSpecialty(
        "fertility-ivf", "Fertility & IVF", "Women's health",
        "Infertility evaluation and assisted reproduction (IVF).",
        ("ivf", "infertility", "fertility", "in vitro fertilisation", "in vitro fertilization"),
    ),
    CanonicalSpecialty(
        "ophthalmology", "Ophthalmology", "Eyes & vision",
        "Eye and vision care, including cataract, retina, glaucoma, cornea and LASIK services.",
        ("ophthalmology", "eye care", "cataract", "cataract surgery", "retina", "glaucoma", "cornea",
         "cornea & retina care", "lasik", "eye specialist", "eye doctor", "ophthalmologist"),
    ),
    CanonicalSpecialty(
        "ent", "ENT (Ear, Nose & Throat)", "Ear, nose & throat",
        "Ear, nose, throat, sinus and voice problems.",
        ("ent", "ear nose throat", "ear, nose & throat", "otorhinolaryngology", "ent specialist"),
    ),
    CanonicalSpecialty(
        "urology", "Urology", "Urinary & kidney",
        "Urinary tract, bladder, prostate and genitourinary surgery.",
        ("urology", "urological care", "genitourinary surgery", "urologist"),
    ),
    CanonicalSpecialty(
        "neurology", "Neurology", "Brain & nerves",
        "Non-emergency brain, spine, nerve and muscle conditions.",
        ("neurology", "neurologist", "neuro"),
    ),
    CanonicalSpecialty(
        "neurosurgery", "Neurosurgery", "Brain & nerves",
        "Surgery of the brain, spine and nerves.",
        ("neurosurgery", "neuro surgery", "neurosurgeon"),
    ),
    CanonicalSpecialty(
        "gastroenterology", "Gastroenterology", "Digestive system",
        "Stomach, intestine, liver and digestive conditions.",
        ("gastroenterology", "gastroenterologist", "gastro"),
    ),
    CanonicalSpecialty(
        "dermatology", "Dermatology", "Skin, hair & nails",
        "Skin, hair and nail conditions.",
        ("dermatology", "skin", "dermatologist", "skin care", "skin doctor", "skin specialist"),
    ),
    CanonicalSpecialty(
        "pulmonology", "Pulmonology & Respiratory Medicine", "Lungs & breathing",
        "Lung and breathing conditions, including tuberculosis care.",
        ("pulmonology", "pulmonary medicine", "respiratory medicine", "respiratory disease care",
         "tuberculosis & respiratory disease care", "chest and cough problems", "chest care", "tuberculosis",
         "tb", "chest physician", "pulmonologist"),
    ),
    CanonicalSpecialty(
        "nephrology", "Nephrology", "Urinary & kidney",
        "Kidney conditions and dialysis services.",
        ("nephrology", "dialysis", "nephrologist", "kidney specialist"),
    ),
    CanonicalSpecialty(
        "oncology", "Oncology", "Cancer care",
        "Cancer care including surgical oncology and radiotherapy.",
        ("oncology", "cancer", "surgical oncology", "radiotherapy", "oncologist", "cancer care"),
    ),
    CanonicalSpecialty(
        "dentistry", "Dentistry", "Teeth & mouth",
        "Dental and oral care, implants, orthodontics, prosthodontics and oral surgery.",
        ("dentistry", "dental", "dental care", "dental implants", "oral care", "orthodontics", "prosthodontics",
         "oral surgery", "oral & maxillofacial surgery", "multispeciality dental care", "dentist"),
    ),
    CanonicalSpecialty(
        "psychiatry-mental-health", "Psychiatry & Mental Health", "Mental health",
        "Mental-health assessment and care.",
        ("mental healthcare", "mental health", "psychiatry", "psychiatrist"),
    ),
    CanonicalSpecialty(
        "rheumatology", "Rheumatology", "Bones, joints & muscles",
        "Arthritis and autoimmune joint conditions.",
        ("rheumatology", "rheumatologist"),
    ),
    CanonicalSpecialty(
        "plastic-surgery", "Plastic Surgery", "Skin, hair & nails",
        "Plastic and reconstructive surgery.",
        ("plastic surgery", "plastic & reconstructive surgery", "plastic and reconstructive surgery",
         "reconstructive surgery", "plastic surgeon"),
    ),
    CanonicalSpecialty(
        "physiotherapy", "Physiotherapy", "Bones, joints & muscles",
        "Physical rehabilitation and physiotherapy.",
        ("physiotherapy", "physiotherapist", "physio"),
    ),
    CanonicalSpecialty(
        "ayurveda", "Ayurveda", "Traditional medicine",
        "Ayurvedic treatment (AYUSH system).",
        ("ayurveda", "ayurvedic treatment", "ayurvedic"),
    ),
    CanonicalSpecialty(
        "diabetes-care", "Diabetes Care", "Hormones & metabolism",
        "Diabetes-related outpatient care.",
        ("diabetes care", "diabetology", "diabetologist"),
    ),
    CanonicalSpecialty(
        "laboratory-services", "Laboratory Services", "Diagnostics",
        "Diagnostic laboratory services.",
        ("laboratory service", "laboratory services", "labortary service", "lab services", "pathology lab"),
    ),
    CanonicalSpecialty(
        "anaesthesiology", "Anaesthesiology", "Hospital services",
        "Anaesthesia services (not a routine OPD booking department).",
        ("anaesthesiology", "anesthesiology", "anaesthesia", "anesthesia"),
        is_bookable=False,
    ),
    CanonicalSpecialty(
        "emergency-trauma", "Emergency & Trauma Care", "Emergency",
        "Emergency and trauma services listed by the hospital. Not bookable: in an emergency, go directly or call 112.",
        ("emergency", "emergency care", "trauma", "trauma care", "trauma & emergency", "emergency & trauma care",
         "trauma and emergency", "emergency and trauma care"),
        is_bookable=False,
    ),
    CanonicalSpecialty(
        "critical-care", "Critical Care", "Hospital services",
        "Intensive care (ICU) services listed by the hospital. Not bookable.",
        ("critical care", "icu", "intensive care"),
        is_bookable=False,
    ),
)

# Phrases that expand to more than one canonical specialty.
MULTI_ALIASES: dict[str, tuple[str, ...]] = {
    "mother & newborn care": ("obstetrics-gynaecology", "neonatology"),
    "mother and newborn care": ("obstetrics-gynaecology", "neonatology"),
    "trauma and tertiary care": ("emergency-trauma",),
}

# Broad descriptors: they set Hospital.is_multispeciality but do not create a specialty link.
MULTISPECIALITY_TERMS: frozenset[str] = frozenset(
    {"multispeciality", "multispecialty", "multi speciality", "multi specialty", "multi-speciality",
     "multi-specialty", "superspeciality", "super speciality", "superspecialty"}
)

# Recognised but intentionally not mapped (too vague to be a department). Logged as INFO.
IGNORED_TERMS: frozenset[str] = frozenset({"tertiary care", "other specialties", "more", "other dental specialties"})

# Configured "closely related" specialties used for tier-2 hospital matching (section 41).
RELATED_SPECIALTIES: dict[str, tuple[str, ...]] = {
    "neurology": ("neurosurgery",),
    "neurosurgery": ("neurology",),
    "paediatrics": ("neonatology",),
    "neonatology": ("paediatrics",),
    "cardiology": ("cardiothoracic-vascular-surgery",),
    "cardiothoracic-vascular-surgery": ("cardiology",),
    "urology": ("nephrology",),
    "nephrology": ("urology",),
    "fertility-ivf": ("obstetrics-gynaecology",),
    "obstetrics-gynaecology": ("fertility-ivf",),
    "orthopaedics": ("physiotherapy",),
    "rheumatology": ("orthopaedics",),
    "physiotherapy": ("orthopaedics",),
    "dermatology": ("plastic-surgery",),
    "diabetes-care": ("general-medicine",),
}

SPECIALTY_BY_SLUG: dict[str, CanonicalSpecialty] = {s.slug: s for s in CANONICAL_SPECIALTIES}


def _build_alias_index() -> dict[str, tuple[str, ...]]:
    index: dict[str, tuple[str, ...]] = {}
    for spec in CANONICAL_SPECIALTIES:
        for alias in (spec.name.lower(), *spec.aliases):
            key = alias.lower()
            if key in index and index[key] != (spec.slug,):
                raise ValueError(f"alias {alias!r} maps to multiple specialties")
            index[key] = (spec.slug,)
    for alias, slugs in MULTI_ALIASES.items():
        index[alias] = slugs
    return index


ALIAS_INDEX: dict[str, tuple[str, ...]] = _build_alias_index()
