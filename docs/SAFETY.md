# Safety, Privacy and Clinical Boundaries

## 1. Non-diagnostic boundary

CarePath is a **navigation and appointment-management tool**. It is not a medical device, does not diagnose,
predict disease or recommend treatment.

* Guidance output names a **type of department** (e.g. "Orthopaedics"), never a condition.
* Recognised concepts describe what the user said ("Joint pain, stiffness or swelling"), not a conclusion.
* Every result carries a disclaimer; the footer and Safety page repeat it.
* Message templates were written to avoid diagnostic phrasing. `tests/test_guidance.py::test_no_diagnostic_language`
  checks every output string for patterns such as "you have", "diagnosed with" and percentages.
* No probabilities or accuracy figures are shown. Confidence is one of three plain categories
  (Clear match / Possible match / Uncertain).
* The hospital workbook contains no clinical labels, so **no model was trained** and no performance metrics exist.

## 2. Emergency screening (runs first)

`backend/app/guidance/red_flags.py` holds deterministic rules evaluated **before** any routing. If any
rule fires, the engine returns immediately with:

* a prominent "Seek urgent medical care now" panel;
* call actions for **112** (national emergency) and **108** (ambulance), plus **Tele-MANAS 14416** for self-harm risk;
* the warning signs it matched (as a safety explanation, not a diagnosis);
* hospitals whose directory entry lists emergency services, as **secondary** information (collapsed, labelled
  "availability is not known");
* **no routine recommendations and no booking action** (`routine_booking_allowed = false`).

Rule categories: severe breathing difficulty, chest pain/pressure, loss of consciousness, heavy/uncontrolled
bleeding (incl. vomiting/coughing blood), seizures, stroke warning signs, severe allergic reaction, major trauma
(road accidents, falls from height, head injury, deep wounds, burns, electric shock, chemical in eye),
self-harm/suicide/overdose, poisoning and venomous bites, pregnancy with warning signs, severe abdominal pain,
fever with meningitis-type signs, unwell newborns/young infants, children with danger signs, heat stroke.

Design choices:

* **Conservative by default.** Any non-negated mention of chest pain is treated as a red flag. Over-triggering
  is the accepted failure mode.
* **Narrow negation.** A red flag is suppressed only when a negator ("no", "not", "without", "denies"…) occurs
  within 3 words before it **in the same clause**. "no fever, chest pain since morning" still triggers.
* **Known look-alikes are handled explicitly**: "stabbing pain" is not a stabbing; "had a stroke 2 years ago" is
  follow-up (routed to Neurology), not an active stroke; "food poisoning" is not poisoning; "allergy and sore throat"
  is not anaphylaxis unless airway words appear.
* The LLM adapter can never run for emergencies and cannot override this layer.
* 31 emergency phrasings and 8 non-emergency look-alikes are pinned in tests.

Non-blocking **caution notes** are shown for concerning but non-emergency descriptions (breathlessness,
dizziness/feeling faint, blood in urine/stool, urinary retention, fever in a child, severe pain, high fever).

## 3. Uncertainty and fallback

| Situation | Behaviour |
|---|---|
| One strong, specific signal | HIGH, one department |
| Strong signals for several departments | MODERATE, at most 3 options, "relates to more than one area" |
| Weak or generic signal (e.g. "headache") | LOW, includes General Medicine |
| Nothing recognised | LOW, General Medicine only ("general clinical assessment"), `fallback_used` |
| Description is about a child | Paediatrics replaces adult General Medicine |
| Recommended specialty not offered by any hospital | Dropped (only active, bookable, listed specialties can be returned) |

Hospital matches are ordered transparently: hospitals that list the department → hospitals listing a
configured related department → multispeciality hospitals (labelled "please call to confirm"), then by name.
Government vs Private is a filter, never a ranking signal. There is no "AI score".

## 4. Optional language-model adapter

Off by default (`GUIDANCE_LLM_PROVIDER=none`). If enabled (local Ollama), it is only consulted when the rules
are LOW confidence, must return `{"specialty_slugs": [...]}`, is strictly parsed, and any slug outside the
allowed list is discarded. Its suggestions are capped at LOW confidence and labelled as model suggestions.
The application is fully functional without it.

## 5. Privacy

* **Symptom text is not stored.** It is processed in memory and is not written to the database or logs. Logs record
  only routing metadata (red-flag codes, concept codes, top specialty, confidence).
* The guidance *result* is kept in the browser's `sessionStorage` for the current tab so a refresh works. It is never
  placed in a URL and disappears when the tab closes.
* Patient accounts hold name, email, optional phone. No medical history, government ID, insurance or payment data.
* Staff see appointments and patient names only for hospitals they are assigned to; admin oversight pages show no
  symptom content (none exists).
* Passwords are hashed with Argon2; JWTs, passwords and secrets are never logged (a test enforces this); failed
  logins for unknown emails log a truncated hash, not the address; query strings are not logged.

## 6. Data accuracy caveats shown to users

* Directory details may be incomplete or out of date; users are asked to confirm by phone.
* Missing addresses/phones are shown as "not listed"; suspicious values (e.g. a phone that probably lost its leading 0)
  are shown exactly as published, with a note.
* A source link appears only for the 19 entries that have one. There is no blanket "verified" badge.
* No map, distance, rating, fee, bed availability or waiting-time estimate is shown, because the data has none.
* In development, appointment slots are labelled **Demo slot**, with a note that they are not published by the hospital.

## 7. Production caveats (not addressed by this MVP)

* **Clinical safety review.** The red-flag and routing rules were written from general triage knowledge by an
  engineer. They need review and sign-off by qualified clinicians, a hazard log, and periodic re-validation with real
  (appropriately governed) usage data.
* **Regulatory.** Assess whether any feature could be regulated as software as a medical device in the target
  jurisdiction, and obtain legal review of disclaimers and consent.
* **Privacy/security.** DPDP Act (India) compliance, data-retention policy, consent records, DPIA; move JWTs to
  httpOnly cookies; add rate limiting, account lockout, password reset and email verification, audit trails for
  staff actions, security testing and dependency scanning.
* **Provider verification.** Institutional verification of hospital details and of staff/doctor identities
  (e.g. medical registration checks) before real bookings.
* **Operations.** Hospitals must agree to publish slots, define cancellation/no-show policies and handle
  emergencies outside the app. Language support (Punjabi/Hindi) and accessibility audits are needed.
