# Dataset Audit: `Patiala_Hospitals_Verified.xlsx`

All figures below come from programmatic inspection of the workbook (openpyxl, read-only) and
from the importer's own report (`data/import_report.json`), run on 28 Sep 2026.
Workbook SHA-256: `6f99f182e9d92af4399cb2c778d262826614145587bb7636c58694006c76430f`.
The same hash was verified after all imports and tests, so the file was not modified.

## 1. Sheets

| Sheet | Contents | Rows |
|---|---|---|
| `Patiala Hospitals` | Hospital directory (header row + records) | 76 rows = 1 header + 75 data rows |
| `Verification Notes` | Free-text dataset notes | 7 rows (6 non-empty) |

The notes sheet states the directory is a working list (not every clinic in the district), that
telephone numbers are "as published by the cited source", that the specialty column lists
**departments/services, not individual doctors**, and "Last checked: 21 September 2026".

## 2. Fields and completeness (74 non-blank records)

| Column | Missing / blank | Raw cell types | Notes |
|---|---|---|---|
| Hospital Name | 0 | str 74 | Some trailing spaces and lower-case names, preserved (trimmed only) |
| Category | 0 | str 74 | 1 invalid value (see §3) |
| Specialist / Major Specialties | 1 (row 24 is a single space) | str 74 | Semi-structured; one value starts with a non-breaking space (row 25) |
| Address | 1 (row 34) | str 73, empty 1 | Row 33 begins with a literal `Address\n` label |
| District | 0 | str 74 | Always `Patiala`, even for Rajpura, Samana and Nabha entries |
| State | 0 | str 74 | Always `Punjab` |
| Pincode | 0 | str 16, **int 58** | Mixed types: normalised to text |
| Telephone | 0 | str 46, **int 28** | Mixed types: stored as text, never re-formatted |
| Verification Source | **54** | str 20, empty 54 | 19 are http(s) URLs; 1 is plain text (`Arihant hospital`) |

Row 63 is completely blank and is skipped.

## 3. Category distribution

| Raw value | Rows | Normalised to |
|---|---|---|
| `Private` | 42 | Private |
| `Private ` (trailing space) | 23 | Private |
| `private ` | 2 | Private |
| `Govt` | 4 | Government |
| `Government` | 2 | Government |
| `Rajindra Hospital, Patiala+B9` | 1 (row 9, AMG Health) | **Unknown** (raw value preserved, warning raised) |

Result: **Private 67, Government 6, Unknown 1**. 29 values were normalised (whitespace/case/abbreviation).
The anomalous value looks like a spreadsheet formula/copy artefact; it is never interpreted as a category
and is never shown to patients as one (the UI says "Category not stated").

## 4. Location data

| PIN code | Records |
|---|---|
| 147001 | 69 |
| 147002 | 3 |
| 147101 | 1 (Samana) |
| 147201 | 1 (Nabha) |

`locality` is derived **only** from the address text, matching whole words for Rajpura, Samana, Nabha
and Patiala. A town name followed by *Road/Highway/Gate/Chowk…* is treated as a street, not a town
(e.g. "Nabha Road, Patiala" is in Patiala city):

| Locality | Records |
|---|---|
| Patiala | 67 |
| Rajpura | 4 |
| Samana | 1 |
| Nabha | 1 |
| Not stated (no address) | 1 |

There are no coordinates. The application does **not** geocode, compute distance or claim "nearest".

## 5. Specialty normalisation

The raw text is kept verbatim in `hospitals.specialty_raw`. It is split on `, ; / |` and newlines; trailing
phrases such as "and more" / "and other specialties" are recognised; each term is matched to an
explicit alias table (`backend/app/taxonomy/specialties.py`). The fuzzy fallback (≥ 90 similarity and a clear
winner) exists for future data but was **not needed**: all terms matched explicit aliases.

* Canonical specialties defined and linked: **30** (every one is used by at least one hospital)
* Hospital ↔ specialty links: **200**
* Unmatched terms: **0**; fuzzy matches: **0**
* `Multispeciality` is a hospital-level flag (15 hospitals), **not** a specialty. "Multispeciality Dental Care" maps to Dentistry and does not set the flag.
* Hospitals with no specific department linked: 2 (AB Lifecare: "multispeciality" only; Heal & Care: blank)

| Canonical specialty | Hospitals | Example source terms |
|---|---|---|
| General Medicine | 25 | general medicine, internal medicine, general care, general hospital |
| General Surgery | 23 | surgery, general surgery, laparoscopic surgery, proctology |
| Obstetrics & Gynaecology | 15 | obstetrics, gynaecology, women's health, maternity |
| Orthopaedics | 15 | orthopaedics, Orthopedist |
| Dentistry | 14 | dentistry, dental, dental implants, orthodontics, oral & maxillofacial surgery |
| Paediatrics | 12 | paediatrics, Pediatries (typo), child care, PICU |
| Emergency & Trauma Care *(not bookable)* | 11 | emergency, trauma care, trauma & emergency |
| Urology | 11 | urology, urological care, genitourinary surgery |
| Ophthalmology | 10 | eye care, cataract, retina, glaucoma, cornea, LASIK |
| Cardiology | 7 | cardiology, interventional/non-invasive cardiology, cardiologist, heart care |
| Critical Care *(not bookable)* | 7 | critical care, ICU |
| Neonatology | 7 | neonatology, NICU, newborn care, premature baby care |
| Neurology | 5 | neurology |
| Dermatology | 4 | dermatology, skin |
| ENT | 4 | ENT |
| Nephrology | 4 | nephrology, dialysis |
| Neurosurgery | 4 | neurosurgery |
| Oncology | 4 | oncology, cancer, surgical oncology, radiotherapy |
| Plastic Surgery | 3 | plastic surgery, plastic & reconstructive surgery |
| Pulmonology & Respiratory Medicine | 3 | pulmonary medicine, tuberculosis & respiratory disease care, chest and cough problems |
| Fertility & IVF | 2 | IVF, infertility |
| Gastroenterology | 2 | gastroenterology |
| Anaesthesiology *(not bookable)* | 1 | Anaesthesiology |
| Ayurveda | 1 | Ayurveda / Ayurvedic treatment |
| Cardiothoracic & Vascular Surgery | 1 | cardiothoracic & vascular surgery |
| Diabetes Care | 1 | diabetes care |
| Laboratory Services | 1 | Labortary service (typo) |
| Physiotherapy | 1 | physiotherapy |
| Psychiatry & Mental Health | 1 | mental healthcare |
| Rheumatology | 1 | rheumatology |

Phrases mapping to two specialties: "mother & newborn care" → Obstetrics & Gynaecology + Neonatology.
The original terms that produced each link are stored in `hospital_specialties.source_terms` and shown as
"Listed as: …" in the UI (sub-service metadata such as *Cataract* or *Surgical Oncology*).

## 6. Source URL coverage

* Valid http(s) source URLs: **19** (rows 2–15, 21–23, 25, 26)
* Non-URL source text: **1** (row 19, `Arihant hospital`): stored raw, no link shown
* No source: **54**

The UI shows **"Source available"** with an external link only for the 19 URLs. The workbook's file name
("Verified") is never turned into a blanket "verified" badge.

## 7. Anomalies found and how they are handled

| Row | Hospital | Anomaly | Handling |
|---|---|---|---|
| 9 | AMG Health | Category `Rajindra Hospital, Patiala+B9` | Unknown + raw preserved + `INVALID_CATEGORY` warning |
| 17 | AB Lifecare hospital | Specialty only "multispeciality" | Multispeciality flag, no specific links (`BROAD_SPECIALTY_ONLY`) |
| 19 | Arihant Hospital | Source is text, not a URL | No link (`SOURCE_NOT_URL`) |
| 24 | Heal & Care Hospital Patiala | Specialty cell is a single space | Imported, no departments (`MISSING_SPECIALTY`) |
| 25 | Deep Hospital | Leading non-breaking space | Cleaned during normalisation |
| 27 | Anmol hospital | Telephone `0175222711` has 10 digits (Patiala landlines with STD code have 11) | Stored as found (`UNUSUAL_PHONE_FORMAT`) |
| 33 | Gian Sagar Medical College & Hospital | Address starts with a literal `Address\n` label | Label removed, raw kept (`ADDRESS_LABEL_REMOVED`, INFO) |
| 33, 49, 58, 60 | Gian Sagar, Mehar, CHC Model Town, Gupta Hospital | Numeric telephone cells starting with 1 (`1762520000`, `1755018665`, `176522237`, `1752218800`): a leading 0 was probably lost in Excel | Stored exactly as found (`PHONE_LEADING_ZERO_POSSIBLY_LOST`); **not** "fixed" |
| 34 | Arora hospital | Address missing | Imported; UI shows "Address not listed" (`MISSING_ADDRESS`) |
| 47 | Longia Eye Hospital | Telephone `93577770999` has 11 digits starting with 9 | Stored as found (`UNUSUAL_PHONE_FORMAT`) |
| 45, 56 | Star Medicity / Dr. G.S. Randhawa Eye Hospital | Same telephone `9779092255` | Both kept, not merged (`SHARED_TELEPHONE`) |
| 63 | — | Completely blank row | Skipped (`BLANK_ROW_SKIPPED`) |
| 76 | Sadhbawna Hospital | Address ends with PIN 147002, Pincode column says 147001 | Both preserved (`PINCODE_ADDRESS_MISMATCH`) |
| many | — | District is always "Patiala" though some are in Rajpura/Samana/Nabha | Locality derived from address only; never assumed to be Patiala city |
| 18 | SP hospital by DR. surinder pal singh | Hospital name contains a person's name | Kept as the hospital name; **no doctor record is created** |

Totals: 13 warnings + 3 info notes (by code: PHONE_LEADING_ZERO_POSSIBLY_LOST 4, SHARED_TELEPHONE 2,
UNUSUAL_PHONE_FORMAT 2, and 1 each of INVALID_CATEGORY, MISSING_SPECIALTY, MISSING_ADDRESS, SOURCE_NOT_URL,
PINCODE_ADDRESS_MISMATCH, BROAD_SPECIALTY_ONLY, ADDRESS_LABEL_REMOVED, BLANK_ROW_SKIPPED).
Patient-relevant notes are shown on the hospital page under "Notes about this directory entry".

## 8. Import decisions

1. **Read-only source.** openpyxl `read_only=True`; the file hash is recorded with each import run.
2. **Idempotent upsert.** Stable key = normalised name + normalised address. Re-running creates 0 duplicates
   (verified: second run → 0 created, 74 unchanged). Rows with identical keys would be imported separately
   with a `POSSIBLE_DUPLICATE` warning, never merged silently.
3. **Admin edits win.** A hospital edited in the admin console is not overwritten by later imports.
4. **Nothing invented.** No doctors, slots, fees, ratings, coordinates, distances or wait times are derived.
   Doctors are created only by authorised staff; slots only by staff/admin (or the clearly-labelled demo seed).
5. **Provenance.** Every hospital stores `source_file`, `source_row`, `category_raw`, `specialty_raw`,
   `verification_source_raw` and a JSON copy of the original cells (`raw_record`, viewable by admins).
6. **Hospitals missing from a later workbook** are reported (`NOT_IN_SOURCE`) but not deleted or deactivated.

## 9. What this dataset cannot support

It has no symptoms, diagnoses, outcomes or labels, so it is **not** a machine-learning training set,
and no accuracy/F1/sensitivity figures are claimed anywhere. It has no individual doctors, schedules,
fees, ratings, coordinates, bed/emergency capacity or queue history, so none of those are displayed or predicted.
