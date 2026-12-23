# Architecture

CarePath Patiala is a two-tier web application: a React single-page app and a FastAPI REST API over a
relational database (SQLite locally, PostgreSQL-ready).

## 1. Component architecture

```mermaid
flowchart TB
    subgraph Browser["Patient / Staff / Admin browser"]
        SPA["React + TypeScript SPA (Vite, MUI, TanStack Query, React Router, RHF + Zod)"]
    end
    SPA -- "HTTPS JSON /api/v1 (JWT bearer)" --> API

    subgraph Backend["FastAPI application (backend/app)"]
        API["REST routers<br/>auth · guidance · hospitals · doctors · slots<br/>appointments · checkin · queues · staff · admin"]
        DEPS["Auth & RBAC dependencies<br/>(JWT, role checks, hospital scoping)"]
        subgraph Guidance["Guidance / safety engine (app/guidance)"]
            RF["1. Red-flag screen (deterministic)"]
            CON["2. Symptom concept rules"]
            CONF["3. Confidence + General Medicine fallback"]
            LLM["4. Optional LLM adapter (off by default,<br/>validated against taxonomy)"]
        end
        subgraph Services["Application services (app/services)"]
            HS["Hospital search & tiered matching"]
            SS["Slots & doctors"]
            BS["Booking (atomic slot claim)"]
            QS["Check-in, tokens & queues"]
            AS["Admin & import audit"]
        end
        ORM["SQLAlchemy 2 ORM · Alembic migrations"]
    end
    API --> DEPS
    API --> Guidance
    API --> Services
    Guidance --> HS
    Services --> ORM
    ORM --> DB[("SQLite (local, WAL)<br/>PostgreSQL-ready via DATABASE_URL")]

    XLSX[/"Patiala_Hospitals_Verified.xlsx<br/>(read-only source)"/] --> IMP["Importer (app/services/importer.py)<br/>openpyxl · normalisation · audit"]
    IMP --> ORM
    IMP --> REP[/"data/import_report.json + .md<br/>import_runs / import_warnings tables"/]
```

Simplified text view:

```
Patient Browser
      |
      v
React + TypeScript (Vite, MUI)
      |  /api/v1 (JSON, JWT)
      v
FastAPI REST API ── Auth/RBAC
      |
      +---------------------+
      |                     |
      v                     v
Guidance/Safety        Application Services
Engine                      +--> Hospital Search
 (red flags first)          +--> Slots & Doctors
      |                     +--> Appointments (atomic)
      |                     +--> Check-in / Queue
      +----------+----------+
                 |
                 v
          SQLAlchemy ORM (+ Alembic)
                 |
                 v
     SQLite (local)  ·  PostgreSQL-ready

Excel workbook (read-only) --> importer --> Hospital / Specialty / HospitalSpecialty tables
```

### Backend layout

| Path | Responsibility |
|---|---|
| `app/core/` | Settings (env vars), JWT + Argon2, structured JSON logging, error model, injectable clock |
| `app/db/` | Engine/session (SQLite pragmas), `UTCDateTime` type, declarative base |
| `app/models/` | ORM entities and enums |
| `app/schemas/` | Pydantic v2 request/response models |
| `app/taxonomy/` | Canonical specialties, alias table, normaliser |
| `app/guidance/` | Red-flag rules, concept rules, engine, optional LLM adapter |
| `app/services/` | Importer, hospital search, slots/doctors, booking, queue, staff dashboard, admin |
| `app/api/` | Routers, auth dependencies, serializers |
| `app/scripts/` | `import_hospitals`, `seed_demo` CLIs |
| `migrations/` | Alembic environment and versioned migrations |

A separate repository layer was not added: services use SQLAlchemy directly, which keeps the
atomic SQL statements (conditional `UPDATE`s, `RETURNING`) visible where the business rule lives.

### Frontend layout

| Path | Responsibility |
|---|---|
| `src/services/` | `fetch` client (`ApiError` with backend error code) and typed endpoint functions |
| `src/hooks/useAuth.tsx` | Session (token in localStorage), current user, role helpers |
| `src/layouts/AppLayout.tsx` | Role-aware navigation, safety footer |
| `src/components/` | Hospital card, chips, empty/error/loading states, route guard |
| `src/features/guidance` | Symptom form, results, emergency panel |
| `src/features/hospitals` | Search, hospital detail, slot selection & booking |
| `src/features/appointments` | Dashboard, list, detail, confirmation, check-in, queue token |
| `src/features/staff` | Staff dashboard, queue, appointments, availability, doctors |
| `src/features/admin` | Overview, hospitals, users, specialties, operations, import audit |

## 2. Data model

```mermaid
erDiagram
    USER ||--o| PATIENT_PROFILE : has
    USER ||--o{ STAFF_HOSPITAL_ASSIGNMENT : "staff of"
    HOSPITAL ||--o{ STAFF_HOSPITAL_ASSIGNMENT : ""
    HOSPITAL ||--o{ HOSPITAL_SPECIALTY : lists
    SPECIALTY ||--o{ HOSPITAL_SPECIALTY : ""
    HOSPITAL ||--o{ DOCTOR : employs
    DOCTOR ||--o{ DOCTOR_SPECIALTY : ""
    SPECIALTY ||--o{ DOCTOR_SPECIALTY : ""
    HOSPITAL ||--o{ APPOINTMENT_SLOT : offers
    SPECIALTY ||--o{ APPOINTMENT_SLOT : ""
    DOCTOR |o--o{ APPOINTMENT_SLOT : "optional"
    APPOINTMENT_SLOT ||--o{ APPOINTMENT : "≤1 active"
    USER ||--o{ APPOINTMENT : books
    APPOINTMENT ||--o| QUEUE_TOKEN : "issued at check-in"
    QUEUE_DAY ||--o{ QUEUE_TOKEN : ""
    IMPORT_RUN ||--o{ IMPORT_WARNING : ""
```

Key constraints:

* `appointments`: partial unique index `uq_appointments_active_slot` on `slot_id WHERE status <> 'CANCELLED'`
* `appointment_slots`: `CHECK (start_at < end_at)`, `CHECK (capacity >= 1)` (MVP uses capacity 1)
* `queue_days.scope_key` unique (`hospital:specialty:doctor-or-0:date`)
* `queue_tokens`: `UNIQUE (queue_id, token_number)` and `UNIQUE (appointment_id)`
* `hospitals.source_key` unique (idempotent import)
* All timestamps are stored as UTC (`UTCDateTime`); the "appointment day" is computed in `APP_TIMEZONE` (Asia/Kolkata)

Provenance: `hospitals`, `specialties` and import-sourced `hospital_specialties` come from the workbook.
`doctors`, `appointment_slots`, `appointments`, `queue_*` are application data. Demo slots carry `is_demo = true`.

## 3. Roles and access

```mermaid
flowchart LR
    Guest -->|"public"| G["Guidance · hospital search & details · published slots"]
    Patient -->|"own records only"| P["Book · cancel · check in · view token/queue · profile"]
    Staff -->|"assigned hospitals only"| S["Slots · doctors · appointments · check-in on behalf · queue control"]
    Admin --> A["Directory edits · specialties · staff accounts · import re-run/audit · oversight"]
```

Every rule is enforced in the API (`require_roles`, `ensure_hospital_access`, `ensure_can_view`).
Frontend route guards only improve UX. Tests cover 401 (no token / expired / revoked), 403 (wrong role,
other patient's appointment, staff of another hospital).

## 4. Guidance flow

```mermaid
flowchart TD
    T["Symptom text (not stored)"] --> N["Normalise"]
    N --> R{"Red-flag rule matched?<br/>(clause-scoped negation)"}
    R -- yes --> E["EMERGENCY result<br/>112 / 108 · no routine recommendations<br/>hospitals listing emergency services (secondary)"]
    R -- no --> C["Match concepts + explicit clinician requests"]
    C --> K["Child context → Paediatrics instead of adult General Medicine"]
    K --> F["Keep only active, bookable specialties that a hospital lists"]
    F --> Q{"Evidence"}
    Q -- "strong, clear" --> H["HIGH: 1 department"]
    Q -- "strong, competing" --> M["MODERATE: up to 3 departments"]
    Q -- "weak / none" --> L["LOW: + General Medicine fallback<br/>(optional LLM suggestion, validated)"]
    H & M & L --> HM["Tiered hospital matches:<br/>exact → related → multispeciality, then by name"]
```

## 5. Booking flow (double-booking prevention)

```mermaid
sequenceDiagram
    participant A as Patient A
    participant B as Patient B
    participant API as FastAPI
    participant DB as Database
    A->>API: POST /appointments {slot_id}
    B->>API: POST /appointments {slot_id}
    API->>DB: UPDATE slots SET status='BOOKED' WHERE id=? AND status='AVAILABLE' AND start_at>now
    DB-->>API: 1 row (A holds the write lock)
    API->>DB: INSERT appointment (A) · COMMIT
    API-->>A: 201 Created + booking reference
    API->>DB: same UPDATE for B (waits for lock, then sees BOOKED)
    DB-->>API: 0 rows
    API-->>B: 409 SLOT_ALREADY_BOOKED ("choose another time")
```

* No `SELECT`-then-`INSERT`: the conditional `UPDATE` is the claim, and its row count decides.
* The partial unique index is a second guard at the database level.
* SQLite: WAL journal + 15 s busy timeout; the first write in a transaction takes the database write lock, so
  concurrent claims serialise. PostgreSQL: the same `UPDATE … WHERE status='AVAILABLE'` is atomic under row locking.
* Cancellation is also conditional (`WHERE status='BOOKED'`). A patient cancellation before the start releases the slot;
  a staff cancellation blocks it unless staff choose to release it.

## 6. Check-in and queue flow

```mermaid
sequenceDiagram
    participant P as Patient (or staff)
    participant API as FastAPI
    participant DB as Database
    P->>API: POST /checkin {appointment_id}
    API->>API: authorise · appointment day == today (Asia/Kolkata) · before slot end + 60 min
    API->>DB: UPDATE appointments SET status='CHECKED_IN' WHERE id=? AND status='BOOKED'
    API->>DB: INSERT queue_day ON CONFLICT (scope_key) DO NOTHING
    API->>DB: UPDATE queue_days SET last_token_number = last_token_number + 1 RETURNING last_token_number
    API->>DB: INSERT queue_token (UNIQUE queue_id+token_number) · COMMIT
    API-->>P: 201 token N, position, now serving
    Note over API,DB: Staff: call-next locks the queue row, refuses if a token is already CALLED,<br/>then WAITING→CALLED; complete: CALLED→COMPLETED; not present: CALLED→SKIPPED (appointment NO_SHOW)
```

Appointment states used: `BOOKED → CHECKED_IN → IN_CONSULTATION → COMPLETED`, plus `CANCELLED` (from BOOKED)
and `NO_SHOW` (BOOKED after start, or a skipped token). Token states: `WAITING → CALLED → COMPLETED | SKIPPED`.
Queue order is check-in order. No waiting-time prediction is made.

## 7. Configuration and portability

* All settings come from environment variables / `.env` (`app/core/config.py`, documented in `.env.example`).
* `DATABASE_URL` selects the database; SQLite-specific code is limited to connection pragmas and the
  `ON CONFLICT` dialect choice (implemented for both SQLite and PostgreSQL).
* Alembic migrations are generated from the models, and a test asserts there is no drift between them.
