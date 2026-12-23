# Test Report

Run on **28 Sep 2026** (Windows 11, from a clean checkout state: fresh `backend/.venv` from
`requirements-dev.txt`, fresh `npm ci`, new database via Alembic → import → seed). Every number below was
copied from actual command output; nothing is estimated.

## Environment

| Tool | Version |
|---|---|
| Python | 3.13.3 (venv via `py -3.13`; system default `python` is 3.10.11 and is **not** used) |
| Node.js / npm | v24.18.0 / 11.16.0 |
| SQLite (bundled with Python) | 3.49.1 |
| Key packages | FastAPI 0.141.1, SQLAlchemy 2.1.1, Alembic 1.20.0, Pydantic 2.13.5, PyJWT 2.15.0, pwdlib 0.3.1, pytest 9.1.1; React 19.2, Vite 8.3, MUI 9.4, TypeScript 6.0, Vitest 5.0 |

## 1. Setup procedure (README, verbatim, PowerShell)

```
py -3.13 -m venv .venv ; .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt        → installed OK
python -m alembic upgrade head                        → Running upgrade  -> 0001, initial schema
python -m app.scripts.import_hospitals                → total_source_rows 75, blank_rows_skipped 1,
                                                        hospitals_created 74, Government 6 / Private 67 / Unknown 1,
                                                        valid_source_urls 19, canonical_specialties_linked 30,
                                                        warning_count 13, info_count 3
python -m app.scripts.seed_demo                       → Demo slots created: 150 (+18 same-day slots on re-run)
                                                        "No doctor records were created"
```

Re-running the import: `hospitals_created 0, hospitals_unchanged 74` (CLI and admin UI).
Workbook SHA-256 before and after all runs: `6F99F182E9D92AF4399CB2C778D262826614145587BB7636C58694006C76430F` (unchanged).

## 2. Backend tests

```
cd backend ; python -m pytest -q
315 passed in 12.62s
```

| File | Tests | Covers |
|---|---|---|
| `test_auth.py` | 12 | register, duplicate email, login ok/fail (no enumeration), Argon2 hash, inactive user, forged/invalid token, expired token, logout revocation, 401s, role restrictions, profile & password change |
| `test_importer.py` | 32 | category variants, invalid → Unknown, pincode/telephone as text, phone plausibility, URL detection, locality from address (roads named after towns), synthetic anomaly workbook, idempotent re-import, real-workbook counts, no doctors imported, source file unchanged, warnings recorded, admin edits not overwritten |
| `test_specialty_normalizer.py` | 30 | orthopedist, eye care, child/paediatric aliases, dental, cardiology/heart care, respiratory, IVF, multispeciality flag, sub-service terms, unrecognised text, ambiguous typo refused, clear typo reported, taxonomy integrity |
| `test_guidance.py` | 173 | 31 emergency phrasings bypass routing; 8 non-emergency look-alikes; routine routing for 12 specialties; ambiguity; weak evidence; unmatched → General Medicine; child → Paediatrics; cautions; every output in the controlled taxonomy (53 inputs); no diagnostic language (53 inputs); clause-scoped negation; LLM output validation; API routine + emergency responses |
| `test_hospitals.py` | 16 | search by name, address, specialty, category, pincode, locality; no-result state; wildcard escaping; pagination; transparent tiers; source link only when present; data notes; flagged phone numbers; 404; facets; specialties |
| `test_slots_and_doctors.py` | 15 | staff create for own hospital (201), other hospital (403), patient/anonymous (403/401), admin anywhere, validation (past, reversed, not listed, not bookable), duplicate (409), doctor overlap (409), doctor workflow + deactivation, bulk create, edit/block/unblock/cancel, booked slot not editable, public listing, empty-slot state, staff scoping |
| `test_appointments.py` | 11 | department booking (Mode A), doctor booking (Mode B), invalid slot (404), blocked (409), already booked (409, readable, no stack trace), past (409), patient time clash, cancel → slot released → re-bookable, staff cancel blocks slot, unauthorised access (403/401), scopes |
| `test_queue.py` | 11 | same-day check-in → token, wrong-day rejected, closed after grace, double check-in, other patient/cancelled, unique tokens & check-in order, DB uniqueness, full staff queue cycle incl. unrelated staff 403, staff check-in on behalf, no-show, doctor-scoped queue |
| `test_concurrency.py` | 6 | see below |
| `test_admin_and_migrations.py` | 8 | Alembic upgrade on a fresh file DB with **zero drift** vs. models, overview metrics, staff creation/login, deactivation revokes access, hospital edit & department link, import re-run & audit, specialty management, no symptom text in admin data |
| `test_logging_privacy.py` | 1 | logs contain events but no password, JWT, symptom text, query string or email |

### Concurrency (file-backed SQLite, never `:memory:`)

```
python -m pytest tests/test_concurrency.py -v
test_concurrent_booking_service_level_exactly_one_wins PASSED     (8 threads, 1 slot → 1 success, 7 × SLOT_ALREADY_BOOKED, 1 active appointment)
test_race_harness_detects_unsafe_check_then_act PASSED            (negative control: unsafe SELECT-then-UPDATE lets >1 thread win; a one-off run showed 6/6)
test_concurrent_booking_repeated_over_many_slots PASSED           (10 slots × 4 threads → exactly 1 appointment per slot)
test_concurrent_check_ins_get_unique_sequential_tokens PASSED     (6 simultaneous check-ins → tokens 1..6, one queue)
test_concurrent_duplicate_check_in_for_same_appointment PASSED    (4 threads, 1 appointment → 1 token)
test_two_http_clients_race_for_one_slot PASSED                    (live uvicorn process, 5 rounds × 2 HTTP clients → always [201, 409])
6 passed in 5.61s
```

### Emergency routing

```
python -m pytest tests/test_guidance.py -k "emergency or red_flags or llm_never" -q
43 passed, 130 deselected in 0.65s
```

## 3. Frontend checks

```
cd frontend
npm test            → Test Files 2 passed (2) · Tests 16 passed (16)
npm run typecheck   → exit 0 (tsc -b --noEmit)
npm run build       → ✓ 1192 modules transformed · built · exit 0
npx oxlint src      → exit 0: 0 errors, 6 warnings (all react(only-export-components), a Fast Refresh hint)
```

Frontend tests: 409 conflict → human-readable message; unknown codes fall back to the backend message; IST
formatting; URL detection; source link only for real URLs; hospital card shows only directory fields (no
rating/fee/distance); missing data marked; flagged phone numbers are not call links; emergency result shows
urgent-care guidance with no booking action; routine result shows recommended specialty and real hospitals;
results page redirects without a result; route guard redirects guests; booking page shows the 409 message and
refetches slots; empty-slot state; guests are asked to sign in.

## 4. End-to-end validation against the running servers

Backend `uvicorn` and the Vite dev server were run locally and the app was driven in a browser. Pages were read
via the DOM, fields were filled via form input, and buttons were activated with DOM `click()`, which runs the same
React handlers.

| Scenario | Result |
|---|---|
| Register a new patient in the UI | Landed on dashboard ("Hello, Harpreet") |
| Routine guidance "I have knee pain that becomes worse when I walk." | Orthopaedics, **Clear match**; 30 real hospitals in 3 tiers (15 exact, 1 related, 14 multispeciality) |
| Park Hospital card | Real address/phone, "Source available" link to parkhospital.in, 31 online slots, *View slots* |
| Book today's demo slot | Confirmation CP-W5CLAQ, Demo badge, "Assigned by the hospital", cancellation policy |
| Same-day check-in | Token **1**, Waiting, 0 ahead; no wait-time estimate |
| Staff dashboard (staff.demo) | 1 appointment, 1 checked in, queue next token 1, 7-day availability table |
| Staff *Call next* → patient view → *Complete* | Patient API: status CALLED, now serving 1 → token COMPLETED |
| Staff adds a clinician (named as an E2E test record) and publishes 2 doctor slots | Created; shown as demo slots |
| **Two patients POST the same doctor slot simultaneously (live server)** | **[201, 409]**, loser gets "Sorry, this slot has just been booked by someone else…" |
| RBAC probes (live) | other-hospital staff block slot **403**, other-hospital queue **403**, patient → admin **403**, patient create slot **403**, anonymous appointments **401**, other patient's appointment **403** |
| Emergency: "crushing chest pain spreading to his left arm…" | "Seek urgent medical care now", 112/108, reason listed, 11 emergency-listed hospitals as secondary info, **no booking action** |
| Admin overview | Live counts (74 hospitals, 6/67/1, 19 source URLs, 30 specialties); import SHA matches workbook |
| Admin re-run import (UI) | "0 created, 0 updated, 74 unchanged", 16 audit rows |
| Arora hospital / AMG Health pages | "Address not listed" + note; "Category not stated" + note (raw value not shown as a category) |
| Mobile width 375 px, 14 routes (public, guidance, hospital, booking, safety, admin pages) | No horizontal overflow after fix (see §5) |
| **Final run on the clean re-setup** (patient.demo) | Palpitations → Cardiology (Clear match) → Park Hospital → 23:00 slot → CP-PFZK8L → check-in → token 1; stroke signs → emergency, no booking action |

Test data created during the first walkthrough (E2E patient, test clinician, bookings) was removed by deleting the
database before the final clean re-setup; validation bookings from the final run were cleared with
`seed_demo --reset`.

## 4a. Packaged install check (2 Nov 2026)

The release zip was extracted to a new folder whose path contains a space, then set up with the scripts only.

| Check | Result |
|---|---|
| `setup.bat` (fresh environment, Python 3.13) | Completed in 136 s: 74 hospitals imported, demo data added, frontend installed |
| `start.bat` | App ready and browser opened in 10 s; health, facets, login, guidance and same-day slots all responded |
| Backend tests, Python 3.13.3 | 315 passed |
| Backend tests, Python 3.11.9 (minimum supported) | 315 passed |
| Frontend tests and production build | 16 passed, build OK |
| Workbook SHA-256 after all runs | `6F99F182…430F` (unchanged) |

## 5. Defects found during verification (all fixed and re-tested)

| # | Defect | Fix |
|---|---|---|
| 1 | Red flag missed "fell from **the** roof" | Pattern accepts articles/possessives; test pinned |
| 2 | Locality mislabelled "Nabha Road, Patiala" / "Rajpura Road, … Patiala" as Nabha/Rajpura (3 hospitals) | Town followed by Road/Highway/Gate/… is not a locality; 9 regression cases; re-import updated exactly 3 records |
| 3 | Tap-to-call links offered for directory numbers flagged as probably incomplete | `telephone_note` from the importer's checks; UI shows text + note instead of a link |
| 4 | MUI tooltips replaced accessible names of links/chips | Theme default `describeChild` |
| 5 | Visually-hidden "(opens in a new tab)" used `width: 1` (100% in `sx`) → 558 px page width on phones | Pixel-based visually-hidden style |
| 6 | `<div>` nested in `<p>` in page header | Subtitle container rendered as `div` |
| 7 | Signing out from a protected page landed on /login | Navigate home before clearing the session |
| 8 | Demo seed created no same-day slots when run after ~22:30 IST | 15-minute same-day slots until 23:45 |
| 9 | Frontend tests leaked DOM between tests | Explicit Testing Library cleanup |
| 10 | README said 54 hospitals lacked a source URL | Corrected to 55 (54 blank + 1 non-URL) |
| 11 | `start.bat` readiness check used 127.0.0.1, but the dev server listens on localhost, so the browser never opened | Check now uses localhost |

## 6. Not verified

* **PostgreSQL**: not available in the environment; the code is written to be portable but is untested on it.
* **Optional Ollama LLM adapter**: unit-tested with a fake adapter only; no real model was run.
* **Visual review via screenshots**: not done; layout was checked programmatically (overflow, console errors)
  instead. Playwright was not added.
* Load/performance testing beyond the concurrency tests above.
