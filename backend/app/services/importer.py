"""Hospital directory importer (read-only source workbook -> Hospital/Specialty tables).

Design rules (see docs/DATASET_AUDIT.md):
* The workbook is opened read-only and never written.
* Fully blank rows are skipped and counted.
* Suspicious values are preserved raw, given a safe normalised fallback and reported.
* Re-running is idempotent: hospitals are matched on a deterministic source key.
* No doctors, slots, ratings, fees or coordinates are derived from the workbook.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

import openpyxl
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import PROJECT_ROOT, get_settings
from app.core.logging import log_event
from app.models import (
    Hospital,
    HospitalCategory,
    HospitalSpecialty,
    ImportRun,
    ImportStatus,
    ImportWarning,
    LinkSource,
    Specialty,
    SpecialtySource,
)
from app.taxonomy.normalizer import clean_text, normalize_specialty_text
from app.taxonomy.specialties import CANONICAL_SPECIALTIES

logger = logging.getLogger("app.importer")

# Header synonyms -> internal field name. Matching is case/whitespace-insensitive.
HEADER_SYNONYMS: dict[str, tuple[str, ...]] = {
    "name": ("hospital name", "name", "hospital"),
    "category": ("category", "type", "ownership"),
    "specialties": ("specialist / major specialties", "major specialties", "specialties", "specialty", "specialist"),
    "address": ("address",),
    "district": ("district",),
    "state": ("state",),
    "pincode": ("pincode", "pin code", "pin", "postal code"),
    "telephone": ("telephone", "phone", "contact", "contact number"),
    "verification_source": ("verification source", "source", "source url"),
}

CATEGORY_MAP = {
    "govt": HospitalCategory.GOVERNMENT,
    "govt.": HospitalCategory.GOVERNMENT,
    "government": HospitalCategory.GOVERNMENT,
    "private": HospitalCategory.PRIVATE,
}

# Towns inside Patiala district that appear in addresses. Matched as whole words in the
# address only; anything else is left as-is (no geocoding, no guessing).
KNOWN_LOCALITIES = ("Rajpura", "Samana", "Nabha", "Patiala")

_PINCODE_RE = re.compile(r"^[1-9]\d{5}$")
_ADDRESS_PIN_RE = re.compile(r"(?<!\d)(1\d{5})(?!\d)")
_ADDRESS_LABEL_RE = re.compile(r"^\s*address\s*[:\n]\s*", re.IGNORECASE)
_PHONE_RANGE_RE = re.compile(r"^(.*\d)-(\d{1,2})$")


@dataclass
class WarningRecord:
    code: str
    message: str
    severity: str = "WARNING"
    source_row: int | None = None
    field: str | None = None
    raw_value: str | None = None


@dataclass
class ParsedHospital:
    source_row: int
    source_key: str
    name: str
    category: HospitalCategory
    category_raw: str | None
    specialty_raw: str | None
    address: str | None
    locality: str | None
    district: str | None
    state: str | None
    pincode: str | None
    telephone: str | None
    verification_source_url: str | None
    verification_source_raw: str | None
    is_multispeciality: bool
    specialties: dict[str, list[str]]
    raw_record: dict


@dataclass
class ParseResult:
    sheet_name: str
    other_sheets: list[str]
    headers: list[str]
    total_source_rows: int = 0
    blank_rows: list[int] = field(default_factory=list)
    rows_without_name: list[int] = field(default_factory=list)
    hospitals: list[ParsedHospital] = field(default_factory=list)
    warnings: list[WarningRecord] = field(default_factory=list)


class ImportFailure(Exception):
    pass


# ---------------------------------------------------------------------------
# Locating and reading the workbook
# ---------------------------------------------------------------------------


def _header_key(value: object) -> str:
    return clean_text(value).lower()


def _match_headers(row: tuple) -> dict[str, int] | None:
    keys = [_header_key(c) for c in row]
    mapping: dict[str, int] = {}
    for field_name, synonyms in HEADER_SYNONYMS.items():
        for idx, key in enumerate(keys):
            if key in synonyms and idx not in mapping.values():
                mapping[field_name] = idx
                break
    return mapping if "name" in mapping else None


def locate_workbook(explicit: Path | None = None) -> Path:
    """Return the dataset path: explicit > configured > discovered in project root / data/."""
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    candidates.append(Path(get_settings().hospital_dataset_path))
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    for folder in (PROJECT_ROOT / "data", PROJECT_ROOT):
        for path in sorted(folder.glob("*.xlsx")):
            if path.name.startswith("~$"):
                continue
            try:
                wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
                try:
                    for ws in wb.worksheets:
                        for row in ws.iter_rows(max_row=5, values_only=True):
                            if _match_headers(row):
                                return path.resolve()
                finally:
                    wb.close()
            except Exception:  # not a readable workbook; keep looking
                continue
    raise ImportFailure("Hospital workbook not found. Set HOSPITAL_DATASET_PATH or place the .xlsx in the project root.")


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


# ---------------------------------------------------------------------------
# Field normalisation
# ---------------------------------------------------------------------------


def _cell_repr(value: object) -> dict | None:
    if value is None:
        return None
    return {"type": type(value).__name__, "value": str(value)}


def normalize_category(raw: object) -> tuple[HospitalCategory, bool]:
    """Return (category, recognised). Unrecognised values become Unknown (never guessed)."""
    key = clean_text(raw).lower()
    if key in CATEGORY_MAP:
        return CATEGORY_MAP[key], True
    return HospitalCategory.UNKNOWN, False


def normalize_pincode(raw: object) -> str | None:
    if raw is None:
        return None
    if isinstance(raw, bool):
        return clean_text(raw) or None
    if isinstance(raw, int):
        return str(raw)
    if isinstance(raw, float) and raw.is_integer():
        return str(int(raw))
    text = clean_text(raw).replace(" ", "")
    return text or None


def normalize_telephone(raw: object) -> str | None:
    """Convert to text without arithmetic conversion. Numeric cells become their digit string."""
    if raw is None:
        return None
    if isinstance(raw, bool):
        return clean_text(raw) or None
    if isinstance(raw, int):
        return str(raw)
    if isinstance(raw, float):
        return str(int(raw)) if raw.is_integer() else repr(raw)
    text = clean_text(raw)
    return text or None


def telephone_issues(phone: str, was_numeric_cell: bool) -> list[tuple[str, str]]:
    """Heuristic plausibility checks. Values are never changed, only reported."""
    issues: list[tuple[str, str]] = []
    for part in [p.strip() for p in phone.split("/") if p.strip()]:
        range_match = _PHONE_RANGE_RE.match(part)
        main = part
        if range_match and len(re.sub(r"\D", "", range_match.group(1))) >= 10:
            main = range_match.group(1)  # e.g. 0175-2308030-31 (number range)
        digits = re.sub(r"\D", "", main)
        if len(digits) == 10 and digits[0] in "6789":
            continue  # mobile
        if len(digits) == 11 and digits[0] == "0":
            continue  # STD landline or 0-prefixed mobile
        if len(digits) == 12 and digits.startswith("91"):
            continue
        if was_numeric_cell and len(digits) in (9, 10) and digits[0] == "1":
            issues.append((
                "PHONE_LEADING_ZERO_POSSIBLY_LOST",
                f"Telephone '{part}' was stored as a number in the workbook; a leading 0 (STD code) may have been "
                "lost in the source. Stored exactly as found.",
            ))
            continue
        issues.append(("UNUSUAL_PHONE_FORMAT", f"Telephone '{part}' has {len(digits)} digits; stored exactly as found."))
    return issues


def normalize_source(raw: object) -> tuple[str | None, str | None]:
    """Return (url, raw_text). Only syntactically valid http(s) URLs are treated as links."""
    text = clean_text(raw)
    if not text:
        return None, None
    parsed = urlparse(text)
    if parsed.scheme in ("http", "https") and parsed.netloc and "." in parsed.netloc and " " not in text:
        return text, text
    return None, text


# A town name followed by one of these is a street/landmark named after the town
# (e.g. "Nabha Road, Patiala" is in Patiala city, not in Nabha).
_ROAD_SUFFIX = r"(?:road|rd|highway|bypass|gate|chowk|adda|marg)\b"


def derive_locality(address: str | None) -> str | None:
    if not address:
        return None
    for town in KNOWN_LOCALITIES:
        if re.search(rf"\b{town}\b(?![\s.]*{_ROAD_SUFFIX})", address, re.IGNORECASE):
            return town
    return None


def make_source_key(name: str, address: str | None) -> str:
    def norm(value: str | None) -> str:
        return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()

    return f"{norm(name)}|{norm(address)}"[:400]


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------


def parse_workbook(path: Path) -> ParseResult:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        target = None
        header_row_idx = None
        mapping: dict[str, int] = {}
        for ws in wb.worksheets:
            for idx, row in enumerate(ws.iter_rows(max_row=10, values_only=True), start=1):
                found = _match_headers(row)
                if found:
                    target, header_row_idx, mapping = ws, idx, found
                    break
            if target:
                break
        if target is None or header_row_idx is None:
            raise ImportFailure("No worksheet with a 'Hospital Name' header was found.")

        header_cells = next(target.iter_rows(min_row=header_row_idx, max_row=header_row_idx, values_only=True))
        headers = [clean_text(h) for h in header_cells]
        result = ParseResult(
            sheet_name=target.title,
            other_sheets=[ws.title for ws in wb.worksheets if ws.title != target.title],
            headers=headers,
        )
        for missing in set(HEADER_SYNONYMS) - set(mapping):
            result.warnings.append(WarningRecord("MISSING_COLUMN", f"Column for '{missing}' not found in sheet.", field=missing))

        keys_seen: dict[str, int] = {}
        for row_no, row in enumerate(target.iter_rows(min_row=header_row_idx + 1, values_only=True), start=header_row_idx + 1):
            result.total_source_rows += 1
            if all(clean_text(c) == "" for c in row):
                result.blank_rows.append(row_no)
                continue

            def cell(name: str):
                idx = mapping.get(name)
                return row[idx] if idx is not None and idx < len(row) else None

            warn = result.warnings.append
            raw_record = {headers[i] or f"col{i + 1}": _cell_repr(v) for i, v in enumerate(row)}

            name = clean_text(cell("name"))
            if not name:
                result.rows_without_name.append(row_no)
                warn(WarningRecord("MISSING_NAME", "Row has data but no hospital name; not imported.", source_row=row_no))
                continue

            # Category
            category_raw_value = cell("category")
            category_raw = None if category_raw_value is None else str(category_raw_value)
            category, recognised = normalize_category(category_raw_value)
            if not recognised:
                warn(WarningRecord(
                    "INVALID_CATEGORY",
                    f"Category value is not a recognised Government/Private value; stored as Unknown with the raw "
                    f"value preserved.",
                    source_row=row_no, field="category", raw_value=category_raw,
                ))

            # Address
            address_raw = cell("address")
            address = clean_text(address_raw) or None
            if isinstance(address_raw, str) and _ADDRESS_LABEL_RE.match(address_raw):
                address = clean_text(_ADDRESS_LABEL_RE.sub("", address_raw, count=1)) or None
                warn(WarningRecord("ADDRESS_LABEL_REMOVED", "Leading 'Address' label removed from the address text.",
                                   severity="INFO", source_row=row_no, field="address", raw_value=address_raw))
            if not address:
                warn(WarningRecord("MISSING_ADDRESS", "Address is missing; shown as 'Not listed' in the app.",
                                   source_row=row_no, field="address"))

            # Pincode
            pincode_raw = cell("pincode")
            pincode = normalize_pincode(pincode_raw)
            if pincode and not _PINCODE_RE.match(pincode):
                warn(WarningRecord("INVALID_PINCODE", "Pincode is not a 6-digit Indian PIN; stored as found.",
                                   source_row=row_no, field="pincode", raw_value=str(pincode_raw)))
            if not pincode:
                warn(WarningRecord("MISSING_PINCODE", "Pincode is missing.", source_row=row_no, field="pincode"))
            if address and pincode:
                embedded = set(_ADDRESS_PIN_RE.findall(address))
                if embedded and pincode not in embedded:
                    warn(WarningRecord(
                        "PINCODE_ADDRESS_MISMATCH",
                        f"Address text contains PIN {', '.join(sorted(embedded))} but the Pincode column says {pincode}. "
                        "Both preserved; not auto-corrected.",
                        source_row=row_no, field="pincode", raw_value=address,
                    ))

            # Telephone
            phone_raw = cell("telephone")
            telephone = normalize_telephone(phone_raw)
            if telephone:
                for code, message in telephone_issues(telephone, isinstance(phone_raw, (int, float))):
                    warn(WarningRecord(code, message, source_row=row_no, field="telephone", raw_value=str(phone_raw)))
            else:
                warn(WarningRecord("MISSING_TELEPHONE", "Telephone is missing.", source_row=row_no, field="telephone"))

            # Verification source
            source_url, source_text = normalize_source(cell("verification_source"))
            if source_text and not source_url:
                warn(WarningRecord("SOURCE_NOT_URL", "Verification source is not a web URL; no link will be shown.",
                                   source_row=row_no, field="verification_source", raw_value=source_text))

            # Specialties
            specialty_raw_value = cell("specialties")
            specialty_raw = None if specialty_raw_value is None else str(specialty_raw_value)
            norm = normalize_specialty_text(specialty_raw_value)
            if not clean_text(specialty_raw_value):
                warn(WarningRecord("MISSING_SPECIALTY", "Specialty/services text is blank.", source_row=row_no,
                                   field="specialties", raw_value=specialty_raw))
            elif not norm.specialties and norm.is_multispeciality:
                warn(WarningRecord(
                    "BROAD_SPECIALTY_ONLY",
                    "Only a broad 'multispeciality' description is given; no specific departments could be linked.",
                    severity="INFO", source_row=row_no, field="specialties", raw_value=specialty_raw,
                ))
            for term in norm.unmatched:
                warn(WarningRecord("UNMAPPED_SPECIALTY_TERM", f"Specialty term '{term}' is not in the taxonomy; "
                                   "kept in the raw text only.", source_row=row_no, field="specialties", raw_value=term))
            for fz in norm.fuzzy:
                warn(WarningRecord("FUZZY_SPECIALTY_MATCH", f"Term '{fz.term}' matched alias '{fz.alias}' "
                                   f"(score {fz.score}).", source_row=row_no, field="specialties", raw_value=fz.term))

            source_key = make_source_key(name, address)
            if source_key in keys_seen:
                warn(WarningRecord(
                    "POSSIBLE_DUPLICATE",
                    f"Same name and address as row {keys_seen[source_key]}; imported separately, not merged.",
                    source_row=row_no,
                ))
                source_key = f"{source_key}#r{row_no}"
            keys_seen[source_key] = row_no

            result.hospitals.append(ParsedHospital(
                source_row=row_no,
                source_key=source_key,
                name=name,
                category=category,
                category_raw=category_raw,
                specialty_raw=specialty_raw,
                address=address,
                locality=derive_locality(address),
                district=clean_text(cell("district")) or None,
                state=clean_text(cell("state")) or None,
                pincode=pincode,
                telephone=telephone,
                verification_source_url=source_url,
                verification_source_raw=source_text,
                is_multispeciality=norm.is_multispeciality,
                specialties=norm.specialties,
                raw_record=raw_record,
            ))

        # Cross-row observations
        by_phone: dict[str, list[ParsedHospital]] = {}
        by_name: dict[str, list[ParsedHospital]] = {}
        for h in result.hospitals:
            if h.telephone:
                by_phone.setdefault(re.sub(r"\D", "", h.telephone), []).append(h)
            by_name.setdefault(make_source_key(h.name, None), []).append(h)
        for phone, group in by_phone.items():
            if len(group) > 1:
                rows = ", ".join(str(g.source_row) for g in group)
                for g in group:
                    result.warnings.append(WarningRecord(
                        "SHARED_TELEPHONE", f"Telephone {g.telephone} is listed for more than one hospital (rows {rows}).",
                        source_row=g.source_row, field="telephone", raw_value=g.telephone,
                    ))
        for group in by_name.values():
            if len(group) > 1:
                rows = ", ".join(str(g.source_row) for g in group)
                for g in group:
                    result.warnings.append(WarningRecord(
                        "SAME_NAME_DIFFERENT_ADDRESS", f"Hospital name also appears in rows {rows}; kept as separate records.",
                        severity="INFO", source_row=g.source_row, field="name",
                    ))
        for row_no in result.blank_rows:
            result.warnings.append(WarningRecord("BLANK_ROW_SKIPPED", "Completely blank row skipped.", severity="INFO",
                                                 source_row=row_no))
        return result
    finally:
        wb.close()


# ---------------------------------------------------------------------------
# Persisting
# ---------------------------------------------------------------------------


def sync_specialties(db: Session) -> dict[str, Specialty]:
    existing = {s.slug: s for s in db.scalars(select(Specialty))}
    for spec in CANONICAL_SPECIALTIES:
        row = existing.get(spec.slug)
        if row is None:
            row = Specialty(slug=spec.slug, name=spec.name, source=SpecialtySource.TAXONOMY)
            db.add(row)
            existing[spec.slug] = row
        if row.source == SpecialtySource.TAXONOMY:
            row.name = spec.name
            row.description = spec.description
            row.body_system = spec.body_system
            row.is_bookable = spec.is_bookable
    db.flush()
    return existing


_HOSPITAL_FIELDS = (
    "name", "category", "category_raw", "specialty_raw", "address", "locality", "district", "state", "pincode",
    "telephone", "verification_source_url", "verification_source_raw", "is_multispeciality", "source_row",
)


def run_import(db: Session, path: Path | None = None, triggered_by: str = "cli") -> ImportRun:
    """Parse the workbook and upsert hospitals/specialties in one transaction."""
    started = clock.now_utc()
    try:
        workbook = locate_workbook(path)
    except ImportFailure as exc:
        run = ImportRun(started_at=started, finished_at=clock.now_utc(), status=ImportStatus.FAILED,
                        source_file=str(path or get_settings().hospital_dataset_path), triggered_by=triggered_by,
                        summary_json=json.dumps({"error": str(exc)}))
        db.add(run)
        db.commit()
        raise
    sha = file_sha256(workbook)
    parsed = parse_workbook(workbook)

    try:
        specialties = sync_specialties(db)
        existing = {h.source_key: h for h in db.scalars(select(Hospital))}
        created = updated = unchanged = skipped_manual = 0
        warnings = list(parsed.warnings)
        seen_keys: set[str] = set()

        for ph in parsed.hospitals:
            seen_keys.add(ph.source_key)
            hospital = existing.get(ph.source_key)
            values = {f: getattr(ph, f) for f in _HOSPITAL_FIELDS}
            if hospital is not None and hospital.manually_edited_at is not None:
                skipped_manual += 1
                warnings.append(WarningRecord(
                    "SKIPPED_MANUALLY_EDITED", "Hospital was edited by an administrator; source values not re-applied.",
                    severity="INFO", source_row=ph.source_row,
                ))
                continue
            if hospital is None:
                hospital = Hospital(source_key=ph.source_key, is_active=True, **values)
                db.add(hospital)
                created += 1
            else:
                changed = any(getattr(hospital, f) != v for f, v in values.items())
                for f, v in values.items():
                    setattr(hospital, f, v)
                updated += int(changed)
                unchanged += int(not changed)
            hospital.source_file = workbook.name
            hospital.raw_record = json.dumps(ph.raw_record, ensure_ascii=False)
            hospital.imported_at = started
            db.flush()

            # Replace IMPORT-sourced specialty links; ADMIN-added links are left untouched.
            current = {link.specialty_id: link for link in hospital.specialty_links}
            wanted = {specialties[slug].id: terms for slug, terms in ph.specialties.items()}
            for spec_id, link in list(current.items()):
                if link.source == LinkSource.IMPORT and spec_id not in wanted:
                    hospital.specialty_links.remove(link)
            for spec_id, terms in wanted.items():
                link = current.get(spec_id)
                joined = "; ".join(terms)
                if link is None:
                    hospital.specialty_links.append(HospitalSpecialty(
                        specialty_id=spec_id, source=LinkSource.IMPORT, source_terms=joined))
                elif link.source == LinkSource.IMPORT:
                    link.source_terms = joined

        for key, hospital in existing.items():
            if key not in seen_keys:
                warnings.append(WarningRecord(
                    "NOT_IN_SOURCE",
                    f"Previously imported hospital '{hospital.name}' is not in the current workbook; left unchanged "
                    "(not deleted or deactivated).",
                ))
        db.flush()

        summary = build_summary(db, parsed, workbook, sha, created, updated, unchanged, skipped_manual, warnings)
        run = ImportRun(
            started_at=started, finished_at=clock.now_utc(), status=ImportStatus.SUCCESS,
            source_file=str(workbook), source_sha256=sha, sheet_name=parsed.sheet_name,
            triggered_by=triggered_by, summary_json=json.dumps(summary, ensure_ascii=False),
        )
        run.warnings = [
            ImportWarning(severity=w.severity, code=w.code, source_row=w.source_row, field=w.field,
                          message=w.message, raw_value=w.raw_value)
            for w in warnings
        ]
        db.add(run)
        db.commit()
    except Exception:
        db.rollback()
        run = ImportRun(started_at=started, finished_at=clock.now_utc(), status=ImportStatus.FAILED,
                        source_file=str(workbook), source_sha256=sha, sheet_name=parsed.sheet_name,
                        triggered_by=triggered_by, summary_json=json.dumps({"error": "import failed; see server log"}))
        db.add(run)
        db.commit()
        logger.exception("import.failed")
        raise

    log_event(logger, "import.completed", run_id=run.id, created=created, updated=updated, unchanged=unchanged,
              hospitals_in_file=len(parsed.hospitals), blank_rows=len(parsed.blank_rows), warnings=len(warnings))
    return run


def build_summary(db: Session, parsed: ParseResult, workbook: Path, sha: str, created: int, updated: int,
                  unchanged: int, skipped_manual: int, warnings: list[WarningRecord]) -> dict:
    hospitals = parsed.hospitals
    category_counts = {c.value: 0 for c in HospitalCategory}
    categories_normalized = 0
    for h in hospitals:
        category_counts[h.category.value] += 1
        if h.category != HospitalCategory.UNKNOWN and h.category_raw != h.category.value:
            categories_normalized += 1
    specialty_hospital_counts: dict[str, int] = {}
    for h in hospitals:
        for slug in h.specialties:
            specialty_hospital_counts[slug] = specialty_hospital_counts.get(slug, 0) + 1
    locality_counts: dict[str, int] = {}
    for h in hospitals:
        key = h.locality or "Not stated"
        locality_counts[key] = locality_counts.get(key, 0) + 1
    by_code: dict[str, int] = {}
    for w in warnings:
        by_code[w.code] = by_code.get(w.code, 0) + 1
    return {
        "source_file": workbook.name,
        "source_sha256": sha,
        "sheet_name": parsed.sheet_name,
        "other_sheets": parsed.other_sheets,
        "headers": parsed.headers,
        "total_source_rows": parsed.total_source_rows,
        "blank_rows_skipped": len(parsed.blank_rows),
        "blank_row_numbers": parsed.blank_rows,
        "rows_without_name_skipped": len(parsed.rows_without_name),
        "hospitals_in_file": len(hospitals),
        "hospitals_created": created,
        "hospitals_updated": updated,
        "hospitals_unchanged": unchanged,
        "hospitals_skipped_manual_edit": skipped_manual,
        "category_counts": category_counts,
        "categories_normalized": categories_normalized,
        "unknown_categories": category_counts[HospitalCategory.UNKNOWN.value],
        "raw_category_values": sorted({h.category_raw or "" for h in hospitals}),
        "missing_specialty": sum(1 for h in hospitals if not clean_text(h.specialty_raw)),
        "no_specific_specialty_linked": sum(1 for h in hospitals if not h.specialties),
        "multispeciality_flagged": sum(1 for h in hospitals if h.is_multispeciality),
        "missing_address": sum(1 for h in hospitals if not h.address),
        "missing_telephone": sum(1 for h in hospitals if not h.telephone),
        "missing_pincode": sum(1 for h in hospitals if not h.pincode),
        "valid_source_urls": sum(1 for h in hospitals if h.verification_source_url),
        "source_values_not_url": sum(1 for h in hospitals if h.verification_source_raw and not h.verification_source_url),
        "without_source_url": sum(1 for h in hospitals if not h.verification_source_url),
        "canonical_specialties_in_taxonomy": len(CANONICAL_SPECIALTIES),
        "canonical_specialties_linked": len(specialty_hospital_counts),
        "specialty_hospital_counts": dict(sorted(specialty_hospital_counts.items(), key=lambda kv: (-kv[1], kv[0]))),
        "hospital_specialty_links": sum(len(h.specialties) for h in hospitals),
        "locality_counts": locality_counts,
        "district_values": sorted({h.district or "" for h in hospitals}),
        "warning_count": sum(1 for w in warnings if w.severity == "WARNING"),
        "info_count": sum(1 for w in warnings if w.severity == "INFO"),
        "warnings_by_code": dict(sorted(by_code.items())),
    }


def write_report_files(run: ImportRun, out_dir: Path) -> tuple[Path, Path]:
    """Write machine-readable JSON and human-readable Markdown import reports."""
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = json.loads(run.summary_json or "{}")
    warnings = [
        {"severity": w.severity, "code": w.code, "source_row": w.source_row, "field": w.field,
         "message": w.message, "raw_value": w.raw_value}
        for w in run.warnings
    ]
    json_path = out_dir / "import_report.json"
    json_path.write_text(json.dumps({"run_id": run.id, "status": run.status.value,
                                     "started_at": run.started_at.isoformat(), "summary": summary,
                                     "warnings": warnings}, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = [
        "# Hospital Import Report",
        "",
        f"- Run ID: {run.id}  |  Status: **{run.status.value}**  |  Started (UTC): {run.started_at.isoformat()}",
        f"- Source: `{summary.get('source_file')}` (sheet `{summary.get('sheet_name')}`), SHA-256 `{summary.get('source_sha256')}`",
        "",
        "## Counts",
        "",
        "| Metric | Value |",
        "|---|---|",
    ]
    for key in ("total_source_rows", "blank_rows_skipped", "rows_without_name_skipped", "hospitals_in_file",
                "hospitals_created", "hospitals_updated", "hospitals_unchanged", "hospitals_skipped_manual_edit",
                "categories_normalized", "unknown_categories", "missing_specialty", "no_specific_specialty_linked",
                "multispeciality_flagged", "missing_address", "missing_telephone", "valid_source_urls",
                "source_values_not_url", "without_source_url", "canonical_specialties_linked",
                "hospital_specialty_links", "warning_count", "info_count"):
        lines.append(f"| {key} | {summary.get(key)} |")
    lines += ["", "## Category distribution", "", "| Category | Hospitals |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in summary.get("category_counts", {}).items()]
    lines += ["", "## Locality (derived from address text only)", "", "| Locality | Hospitals |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in summary.get("locality_counts", {}).items()]
    lines += ["", "## Canonical specialty coverage", "", "| Specialty slug | Hospitals |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in summary.get("specialty_hospital_counts", {}).items()]
    lines += ["", "## Warnings and notes", "", "| Severity | Code | Row | Field | Message | Raw value |", "|---|---|---|---|---|---|"]
    for w in warnings:
        raw = (w["raw_value"] or "").replace("|", "\\|").replace("\n", "\\n")
        lines.append(f"| {w['severity']} | {w['code']} | {w['source_row'] or ''} | {w['field'] or ''} | "
                     f"{w['message'].replace('|', '/')} | {raw} |")
    md_path = out_dir / "import_report.md"
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, md_path
