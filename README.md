# CarePath Patiala

CarePath Patiala is a healthcare navigation and appointment-management application for Patiala, Punjab. It helps patients find hospitals and departments, use symptom-based guidance, book appointments, check in, and follow digital queues. Staff and administrators get hospital-scoped workflows for appointments, doctors, availability, and directory operations.

> **CarePath is navigation support, not a medical diagnosis or medical advice.** Emergency symptoms are handled by a deterministic red-flag screen before routine guidance.

## Features

- Symptom-based department guidance with deterministic red-flag screening
- Hospital search and filtering by locality, category, pincode, and specialty
- Hospital profiles sourced from the included Patiala hospital workbook
- Patient registration, login, profiles, appointment booking, cancellation, check-in, and queue tokens
- Staff workflows for assigned hospitals, doctors, slots, check-in, and queue control
- Admin workflows for hospitals, specialties, staff accounts, imports, and operations
- Optional local Ollama adapter for low-confidence guidance; the app works without it
- Atomic booking and queue operations to prevent double booking

## Technology

| Area | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite, MUI, TanStack Query, React Router, React Hook Form, Zod |
| Backend | Python 3.11+, FastAPI, Pydantic, SQLAlchemy, Alembic, PyJWT |
| Database | SQLite for local development; PostgreSQL-ready |
| Data | OpenPyXL workbook importer and canonical specialty taxonomy |
| Tests | pytest, Vitest, React Testing Library |

## Quick start on Windows

Requirements:

- Python 3.11 or newer
- Node.js 20.19+, 22.12+, or a newer supported release

1. Run `setup.bat` from the project root.
2. Run `start.bat`.
3. Open `http://localhost:5173`.

`setup.bat` creates `backend/.venv`, installs dependencies, runs database migrations, imports the hospital workbook, seeds demo users and slots, and installs frontend packages. `start.bat` refreshes demo slots, starts the backend on port `8000` and the frontend on port `5173`, and opens the app.

## Manual setup

### 1. Configure the environment

Copy the example environment file:

```bash
cp .env.example .env
```

The default configuration uses SQLite at `backend/carepath.db`. For production, set `ENVIRONMENT=production`, `JWT_SECRET`, and `DATABASE_URL` as described in `.env.example`.

### 2. Set up the backend

```bash
cd backend
python -m venv .venv
```

Activate it:

- Windows PowerShell: `.\.venv\Scripts\Activate.ps1`
- macOS/Linux: `source .venv/bin/activate`

Then install and initialize:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python -m alembic upgrade head
python -m app.scripts.import_hospitals
python -m app.scripts.seed_demo
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The API documentation is available at `http://127.0.0.1:8000/api/v1/docs`.

### 3. Set up the frontend

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` requests to `http://127.0.0.1:8000`.

## Development demo accounts

Demo accounts are local-only and are created by `python -m app.scripts.seed_demo`.

| Role | Email | Password |
|---|---|---|
| Admin | `admin.demo@example.com` | `demo-admin-pass` |
| Staff | `staff.demo@example.com` | `demo-staff-pass` |
| Staff (Rajindra) | `staff2.demo@example.com` | `demo-staff-pass` |
| Patient | `patient.demo@example.com` | `demo-patient-pass` |
| Patient | `patient2.demo@example.com` | `demo-patient-pass` |

The demo seeder creates development availability for today and the next five days. Demo slots are clearly labelled in the UI and can be reset with:

```bash
cd backend
python -m app.scripts.seed_demo --reset
```

## Configuration

The project reads environment variables from `./.env` and `backend/.env`. Important settings include:

| Variable | Purpose |
|---|---|
| `ENVIRONMENT` | `development`, `test`, or `production` |
| `DATABASE_URL` | SQLAlchemy database URL; SQLite is the default |
| `JWT_SECRET` | Required in production and must be at least 32 characters |
| `APP_TIMEZONE` | Appointment day and queue timezone, default `Asia/Kolkata` |
| `HOSPITAL_DATASET_PATH` | Optional path to a hospital workbook |
| `GUIDANCE_LLM_PROVIDER` | `none` or `ollama` |
| `DEMO_MODE` | Marks seeded availability as demo data |
| `CORS_ORIGINS` | Browser origins allowed to call the API |
| `VITE_BACKEND_URL` | Backend target used by the Vite proxy |

See [`.env.example`](.env.example) for all available settings.

## Testing

Backend:

```bash
cd backend
python -m pytest -q
```

Frontend:

```bash
cd frontend
npm test
npm run typecheck
npm run lint
npm run build
```

The backend suite covers authentication and RBAC, importer behavior, emergency and routine guidance, appointment and slot concurrency, queue operations, privacy logging, and migrations. The frontend suite covers role guards, guidance states, appointment booking conflicts, hospital cards, and formatting.

## Project structure

```text
CarePath_Patiala/
├── backend/
│   ├── app/
│   │   ├── api/          REST routes and auth dependencies
│   │   ├── core/         Settings, security, logging, errors
│   │   ├── db/           SQLAlchemy engine and sessions
│   │   ├── guidance/     Red flags, routing, and optional LLM adapter
│   │   ├── models/       Database entities
│   │   ├── schemas/      Pydantic request/response models
│   │   ├── services/     Booking, queues, imports, staff and admin logic
│   │   └── scripts/      Hospital import and demo seeding commands
│   └── migrations/       Alembic migrations
├── frontend/
│   └── src/
│       ├── features/     Patient, hospital, guidance, staff and admin views
│       ├── components/   Shared UI components
│       ├── hooks/        Authentication state
│       └── services/     API client and typed endpoints
├── data/                 Import reports
├── docs/                 Architecture and safety documentation
└── Patiala_Hospitals_Verified.xlsx
```

## Data and safety

- The included workbook is the read-only source for the hospital directory.
- The importer preserves source values and records anomalies in `data/import_report.json` and `data/import_report.md`.
- Symptom text is processed in memory and is not stored in the database or logs.
- Guidance never claims a diagnosis and no probabilities or medical accuracy scores are shown.
- Hospital and contact data may be incomplete or outdated and must be confirmed directly.

See:

- [Architecture](docs/ARCHITECTURE.md)
- [Safety and privacy boundaries](docs/SAFETY.md)
- [Dataset audit](docs/DATASET_AUDIT.md)
- [Test report](docs/TEST_REPORT.md)
- [Data directory](data/README.md)
