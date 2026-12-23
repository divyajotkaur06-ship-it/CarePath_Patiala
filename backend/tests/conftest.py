"""Shared fixtures.

Every test gets its own FILE-backed SQLite database (copied from a template that has
the schema and the real imported workbook), never :memory:. Time is frozen at a known
instant so same-day rules are deterministic.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

_TMP_ROOT = Path(tempfile.mkdtemp(prefix="carepath-tests-"))
os.environ["ENVIRONMENT"] = "test"
os.environ["JWT_SECRET"] = "test-only-secret-key-that-is-long-enough-123456"
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP_ROOT / 'unused.db').as_posix()}"
os.environ["GUIDANCE_LLM_PROVIDER"] = "none"
os.environ["LOG_LEVEL"] = "WARNING"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core import clock  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.db import session as db_session  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.models import (  # noqa: E402
    AppointmentSlot,
    Hospital,
    PatientProfile,
    SlotStatus,
    Specialty,
    StaffHospitalAssignment,
    User,
    UserRole,
)

get_settings.cache_clear()

# Monday 5 Oct 2026, 09:00 in Asia/Kolkata (03:30 UTC).
FROZEN_NOW = datetime(2026, 10, 5, 3, 30, tzinfo=timezone.utc)
IST = timezone(timedelta(hours=5, minutes=30))
TEST_PASSWORD = "correct-horse-battery"
_PASSWORD_HASH = hash_password(TEST_PASSWORD)


def ist(day_offset: int, hour: int, minute: int = 0) -> datetime:
    """A datetime relative to the frozen 'today' in IST."""
    base = FROZEN_NOW.astimezone(IST).replace(hour=hour, minute=minute, second=0, microsecond=0)
    return base + timedelta(days=day_offset)


@pytest.fixture(scope="session")
def template_db() -> Path:
    from app.services.importer import run_import

    path = _TMP_ROOT / "template.db"
    url = f"sqlite:///{path.as_posix()}"
    engine = db_session.make_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        run_import(db, triggered_by="test-template")
    engine.dispose()
    # Fold the WAL back into the main file so a plain file copy is complete.
    con = sqlite3.connect(path)
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    con.execute("PRAGMA journal_mode=DELETE")
    con.close()
    return path


@pytest.fixture
def db_url(template_db: Path, tmp_path: Path) -> str:
    target = tmp_path / "test.db"
    shutil.copyfile(template_db, target)
    url = f"sqlite:///{target.as_posix()}"
    db_session.configure(url)
    yield url
    db_session.get_engine().dispose()


@pytest.fixture(autouse=True)
def frozen_clock():
    clock.set_now(FROZEN_NOW)
    yield FROZEN_NOW
    clock.set_now(None)


@pytest.fixture
def db(db_url) -> Session:
    session = db_session.session_factory()()
    yield session
    session.close()


@pytest.fixture
def client(db_url) -> TestClient:
    from app.main import app

    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------------------
# Factories
# ---------------------------------------------------------------------------


def hospital_by_name(db: Session, name: str) -> Hospital:
    from sqlalchemy import select

    h = db.scalar(select(Hospital).where(Hospital.name == name))
    assert h is not None, f"hospital {name!r} missing from import"
    return h


def specialty(db: Session, slug: str) -> Specialty:
    from sqlalchemy import select

    s = db.scalar(select(Specialty).where(Specialty.slug == slug))
    assert s is not None
    return s


_counter = {"n": 0}


def make_user(db: Session, role: UserRole = UserRole.PATIENT, hospitals: list[Hospital] | None = None,
              email: str | None = None, active: bool = True) -> User:
    _counter["n"] += 1
    user = User(email=email or f"user{_counter['n']}@example.com", full_name=f"Test User {_counter['n']}",
                password_hash=_PASSWORD_HASH, role=role, is_active=active)
    if role == UserRole.PATIENT:
        user.patient_profile = PatientProfile(phone=None)
    db.add(user)
    db.flush()
    for h in hospitals or []:
        db.add(StaffHospitalAssignment(user_id=user.id, hospital_id=h.id))
    db.commit()
    return user


def auth(user: User) -> dict[str, str]:
    token, _ = create_access_token(user_id=user.id, role=user.role.value, token_version=user.token_version)
    return {"Authorization": f"Bearer {token}"}


def make_slot(db: Session, hospital: Hospital, spec: Specialty, start: datetime, minutes: int = 30,
              status: SlotStatus = SlotStatus.AVAILABLE, doctor_id: int | None = None) -> AppointmentSlot:
    slot = AppointmentSlot(hospital_id=hospital.id, specialty_id=spec.id, doctor_id=doctor_id,
                           start_at=start.astimezone(timezone.utc),
                           end_at=(start + timedelta(minutes=minutes)).astimezone(timezone.utc),
                           status=status, capacity=1, is_demo=True)
    db.add(slot)
    db.commit()
    return slot


@pytest.fixture
def park(db) -> Hospital:
    return hospital_by_name(db, "Park Hospital, Patiala")


@pytest.fixture
def rajindra(db) -> Hospital:
    return hospital_by_name(db, "Rajindra Hospital, Patiala")


@pytest.fixture
def cardiology(db) -> Specialty:
    return specialty(db, "cardiology")


@pytest.fixture
def patient(db) -> User:
    return make_user(db, UserRole.PATIENT)


@pytest.fixture
def other_patient(db) -> User:
    return make_user(db, UserRole.PATIENT)


@pytest.fixture
def park_staff(db, park) -> User:
    return make_user(db, UserRole.HOSPITAL_STAFF, [park])


@pytest.fixture
def rajindra_staff(db, rajindra) -> User:
    return make_user(db, UserRole.HOSPITAL_STAFF, [rajindra])


@pytest.fixture
def admin(db) -> User:
    return make_user(db, UserRole.ADMIN)
