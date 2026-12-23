import json
from pathlib import Path

import openpyxl
import pytest
from sqlalchemy import func, select

from app.core.config import PROJECT_ROOT
from app.models import Doctor, Hospital, HospitalCategory, HospitalSpecialty, ImportWarning
from app.services.importer import (
    derive_locality,
    file_sha256,
    locate_workbook,
    normalize_category,
    normalize_pincode,
    normalize_source,
    normalize_telephone,
    parse_workbook,
    run_import,
    telephone_issues,
)

REAL_WORKBOOK = PROJECT_ROOT / "Patiala_Hospitals_Verified.xlsx"


# ---------------------------------------------------------------------------
# Field-level normalisation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("raw,expected", [
    ("Govt", HospitalCategory.GOVERNMENT), ("Government", HospitalCategory.GOVERNMENT),
    (" government ", HospitalCategory.GOVERNMENT), ("Private", HospitalCategory.PRIVATE),
    ("private ", HospitalCategory.PRIVATE), ("Private ", HospitalCategory.PRIVATE),
])
def test_category_variants_normalised(raw, expected):
    assert normalize_category(raw) == (expected, True)


@pytest.mark.parametrize("raw", ["Rajindra Hospital, Patiala+B9", "", None, "Trust", "semi-govt"])
def test_invalid_category_becomes_unknown(raw):
    assert normalize_category(raw) == (HospitalCategory.UNKNOWN, False)


def test_pincode_normalised_to_string():
    assert normalize_pincode(147001) == "147001"
    assert normalize_pincode(147001.0) == "147001"
    assert normalize_pincode(" 147 002 ") == "147002"
    assert normalize_pincode(None) is None


def test_telephone_preserved_as_text():
    assert normalize_telephone(7973540409) == "7973540409"
    assert normalize_telephone(9814899690.0) == "9814899690"
    assert normalize_telephone("0175-2222002 / 0175-2222003") == "0175-2222002 / 0175-2222003"
    assert normalize_telephone("098155 74262") == "098155 74262"  # spacing preserved
    assert normalize_telephone(None) is None


def test_telephone_plausibility_is_reported_not_changed():
    assert telephone_issues("0175-2308030-31", False) == []  # number range
    assert telephone_issues("9814899690", True) == []
    codes = [c for c, _ in telephone_issues("1755018665", True)]
    assert codes == ["PHONE_LEADING_ZERO_POSSIBLY_LOST"]
    assert [c for c, _ in telephone_issues("93577770999", True)] == ["UNUSUAL_PHONE_FORMAT"]


@pytest.mark.parametrize("address,expected", [
    ("Adjacent Maharaja Yadvindra Enclave, Near PRTC Workshop, Nabha Road, Patiala", "Patiala"),
    ("SCF-36, Rajpura Road, Opp. Gurudwara Singh Sabha, SST Nagar, Patiala, Punjab", "Patiala"),
    ("Opposite Shiv Mandir, Near Patiala Gate, Nabha, Patiala, Punjab", "Nabha"),
    ("NH-64, Chandigarh–Patiala Highway, Opposite Chitkara University, Rajpura, Patiala, Punjab", "Rajpura"),
    ("Hari Niwas, 37, ITI Road, Rajpura", "Rajpura"),
    ("Opposite Police Station, Samana, Patiala, Punjab", "Samana"),
    ("Patiala Sanour Road", "Patiala"),
    (None, None),
    ("22b, 22b patiala, Patiala", "Patiala"),
])
def test_locality_from_address_ignores_roads_named_after_towns(address, expected):
    assert derive_locality(address) == expected


def test_source_url_only_when_real_url():
    assert normalize_source("https://www.parkhospital.in/patiala/park-hospital-patiala") == (
        "https://www.parkhospital.in/patiala/park-hospital-patiala", "https://www.parkhospital.in/patiala/park-hospital-patiala")
    assert normalize_source("Arihant hospital") == (None, "Arihant hospital")
    assert normalize_source(None) == (None, None)
    assert normalize_source("   ") == (None, None)


# ---------------------------------------------------------------------------
# Synthetic workbook with every known anomaly
# ---------------------------------------------------------------------------


def _synthetic(path: Path) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Hospitals"
    ws.append(["Hospital Name", "Category", "Specialist / Major Specialties", "Address", "District", "State",
               "Pincode", "Telephone", "Verification Source"])
    ws.append(["Alpha Hospital ", "Govt", "Orthopedist, eye care", "1 Mall Road, Patiala", "Patiala", "Punjab",
               "147001", "0175-1234567", "https://alpha.example.org/"])
    ws.append([None] * 9)  # fully blank row
    ws.append(["Beta Clinic", "Rajindra Hospital, Patiala+B9", " ", None, "Patiala", "Punjab", 147002, 9876543210, "Beta"])
    ws.append(["Gamma Care", "private ", "multispeciality", "Main Road, Rajpura", "Patiala", "Punjab", 147001,
               1755000000, None])
    ws.append([None, None, None, None, None, None, None, None, None])  # second blank row
    ws.append(["Delta Dental", "Private", "Dentistry, Some Unknown Service", "Near Bus Stand, Nabha, 147201", "Patiala",
               "Punjab", 147001, "98140 00000", None])
    wb.create_sheet("Notes").append(["Dataset notes"])
    wb.save(path)
    return path


def test_parse_synthetic_workbook(tmp_path):
    parsed = parse_workbook(_synthetic(tmp_path / "synthetic.xlsx"))
    assert parsed.sheet_name == "Hospitals"
    assert parsed.other_sheets == ["Notes"]
    assert parsed.total_source_rows == 6
    assert parsed.blank_rows == [3, 6]
    assert len(parsed.hospitals) == 4
    by_name = {h.name: h for h in parsed.hospitals}

    alpha = by_name["Alpha Hospital"]  # trimmed
    assert alpha.category == HospitalCategory.GOVERNMENT and alpha.category_raw == "Govt"
    assert set(alpha.specialties) == {"orthopaedics", "ophthalmology"}
    assert alpha.specialty_raw == "Orthopedist, eye care"
    assert alpha.verification_source_url == "https://alpha.example.org/"

    beta = by_name["Beta Clinic"]
    assert beta.category == HospitalCategory.UNKNOWN
    assert beta.category_raw == "Rajindra Hospital, Patiala+B9"  # preserved
    assert beta.address is None and beta.specialties == {}
    assert beta.telephone == "9876543210" and beta.pincode == "147002"
    assert beta.verification_source_url is None and beta.verification_source_raw == "Beta"

    gamma = by_name["Gamma Care"]
    assert gamma.category == HospitalCategory.PRIVATE
    assert gamma.is_multispeciality and gamma.specialties == {}
    assert gamma.locality == "Rajpura"
    assert gamma.telephone == "1755000000"

    delta = by_name["Delta Dental"]
    assert delta.locality == "Nabha"
    assert set(delta.specialties) == {"dentistry"}

    codes = {(w.code, w.source_row) for w in parsed.warnings}
    assert ("INVALID_CATEGORY", 4) in codes
    assert ("MISSING_SPECIALTY", 4) in codes
    assert ("MISSING_ADDRESS", 4) in codes
    assert ("SOURCE_NOT_URL", 4) in codes
    assert ("PHONE_LEADING_ZERO_POSSIBLY_LOST", 5) in codes
    assert ("BROAD_SPECIALTY_ONLY", 5) in codes
    assert ("UNMAPPED_SPECIALTY_TERM", 7) in codes
    assert ("PINCODE_ADDRESS_MISMATCH", 7) in codes
    assert ("BLANK_ROW_SKIPPED", 3) in codes and ("BLANK_ROW_SKIPPED", 6) in codes


def test_synthetic_import_is_idempotent(db, tmp_path):
    path = _synthetic(tmp_path / "synthetic.xlsx")
    before = db.scalar(select(func.count()).select_from(Hospital))
    run1 = run_import(db, path=path, triggered_by="test")
    s1 = json.loads(run1.summary_json)
    assert s1["hospitals_created"] == 4 and s1["blank_rows_skipped"] == 2
    run2 = run_import(db, path=path, triggered_by="test")
    s2 = json.loads(run2.summary_json)
    assert s2["hospitals_created"] == 0 and s2["hospitals_unchanged"] == 4
    assert db.scalar(select(func.count()).select_from(Hospital)) == before + 4


# ---------------------------------------------------------------------------
# The real workbook
# ---------------------------------------------------------------------------


def test_real_workbook_is_located_and_parsed():
    path = locate_workbook()
    assert path.name == "Patiala_Hospitals_Verified.xlsx"
    parsed = parse_workbook(path)
    assert parsed.sheet_name == "Patiala Hospitals"
    assert parsed.other_sheets == ["Verification Notes"]
    assert parsed.total_source_rows == 75
    assert len(parsed.blank_rows) == 1
    assert len(parsed.hospitals) == 74


def test_real_import_results(db):
    """The template DB was built by running the real importer once."""
    hospitals = list(db.scalars(select(Hospital)))
    assert len(hospitals) == 74
    counts = {c: sum(1 for h in hospitals if h.category == c) for c in HospitalCategory}
    assert counts == {HospitalCategory.GOVERNMENT: 6, HospitalCategory.PRIVATE: 67, HospitalCategory.UNKNOWN: 1}
    amg = next(h for h in hospitals if h.name == "AMG Health")
    assert amg.category == HospitalCategory.UNKNOWN and amg.category_raw == "Rajindra Hospital, Patiala+B9"
    assert all(isinstance(h.telephone, str) for h in hospitals if h.telephone)
    assert all(isinstance(h.pincode, str) and len(h.pincode) == 6 for h in hospitals)
    rehmat = next(h for h in hospitals if h.name == "Rehmat Multispeciality Hospital")
    assert rehmat.telephone == "7973540409"  # numeric Excel cell stored as text
    arora = next(h for h in hospitals if h.name == "Arora hospital")
    assert arora.address is None  # imported despite missing address
    heal = next(h for h in hospitals if h.name == "Heal & Care Hospital Patiala")
    assert heal.specialty_links == []  # imported despite blank specialty
    assert sum(1 for h in hospitals if h.verification_source_url) == 19
    arihant = next(h for h in hospitals if h.name == "Arihant Hospital")
    assert arihant.verification_source_url is None and arihant.verification_source_raw == "Arihant hospital"
    gian = next(h for h in hospitals if h.name == "Gian Sagar Medical College & Hospital")
    assert gian.address == "Ramnagar, Rajpura, Patiala, Punjab" and gian.locality == "Rajpura"
    park = next(h for h in hospitals if h.name == "Park Hospital, Patiala")
    assert park.specialty_raw.startswith("Cardiology, orthopaedics")  # raw preserved
    assert all(h.source_row and h.source_file == "Patiala_Hospitals_Verified.xlsx" for h in hospitals)
    assert json.loads(park.raw_record)["Pincode"] == {"type": "str", "value": "147002"}


def test_no_doctors_are_created_by_import(db):
    assert db.scalar(select(func.count()).select_from(Doctor)) == 0


def test_reimport_real_workbook_does_not_duplicate_and_does_not_modify_source(db):
    sha_before = file_sha256(REAL_WORKBOOK)
    links_before = db.scalar(select(func.count()).select_from(HospitalSpecialty))
    run = run_import(db, triggered_by="test")
    summary = json.loads(run.summary_json)
    assert summary["hospitals_created"] == 0
    assert summary["hospitals_unchanged"] == 74
    assert db.scalar(select(func.count()).select_from(Hospital)) == 74
    assert db.scalar(select(func.count()).select_from(HospitalSpecialty)) == links_before
    assert file_sha256(REAL_WORKBOOK) == sha_before


def test_import_warnings_recorded(db):
    codes = {w.code for w in db.scalars(select(ImportWarning))}
    assert {"INVALID_CATEGORY", "MISSING_SPECIALTY", "MISSING_ADDRESS", "SOURCE_NOT_URL", "BLANK_ROW_SKIPPED",
            "PINCODE_ADDRESS_MISMATCH", "SHARED_TELEPHONE"} <= codes


def test_manually_edited_hospital_not_overwritten_by_reimport(db):
    from app.core import clock

    park = db.scalar(select(Hospital).where(Hospital.name == "Park Hospital, Patiala"))
    park.telephone = "0175-0000000 (edited)"
    park.manually_edited_at = clock.now_utc()
    db.commit()
    summary = json.loads(run_import(db, triggered_by="test").summary_json)
    assert summary["hospitals_skipped_manual_edit"] == 1
    db.refresh(park)
    assert park.telephone == "0175-0000000 (edited)"
