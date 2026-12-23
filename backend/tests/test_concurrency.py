"""Concurrency tests on a FILE-backed SQLite database (never :memory:).

1. Service level: N threads, each with its own DB connection, released together by a
   barrier, all try to book the same capacity-1 slot.
2. HTTP level: a real uvicorn server process; independent HTTP clients race for the
   same slot.
3. Simultaneous check-ins into one queue receive unique, gap-free token numbers.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from sqlalchemy import func, select, update

from app.core import clock
from app.core.errors import ConflictError
from app.db import session as db_session
from app.models import Appointment, AppointmentSlot, AppointmentStatus, QueueToken, SlotStatus, User, UserRole
from app.services.booking_service import book_slot
from app.services.queue_service import check_in
from tests.conftest import auth, ist, make_slot, make_user

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _race(n: int, target) -> list:
    barrier = threading.Barrier(n)
    results: list = [None] * n

    def worker(i: int) -> None:
        barrier.wait()
        try:
            results[i] = ("ok", target(i))
        except Exception as exc:  # noqa: BLE001 - we record every outcome
            results[i] = ("err", exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    return results


def test_concurrent_booking_service_level_exactly_one_wins(db, park, cardiology):
    assert db.get_bind().url.database.endswith(".db")  # file-backed, not :memory:
    n = 8
    patients = [make_user(db, UserRole.PATIENT) for _ in range(n)]
    slot = make_slot(db, park, cardiology, ist(1, 10))

    def attempt(i: int):
        with db_session.session_factory()() as session:  # independent connection per thread
            user = session.get(User, patients[i].id)
            return book_slot(session, user, slot.id).id

    results = _race(n, attempt)
    successes = [r for r in results if r[0] == "ok"]
    failures = [r for r in results if r[0] == "err"]
    assert len(successes) == 1, results
    assert len(failures) == n - 1
    assert all(isinstance(e, ConflictError) and e.code == "SLOT_ALREADY_BOOKED" for _, e in failures), failures
    db.expire_all()
    active = db.scalar(select(func.count()).select_from(Appointment).where(
        Appointment.slot_id == slot.id, Appointment.status != AppointmentStatus.CANCELLED))
    assert active == 1
    assert db.get(AppointmentSlot, slot.id).status == SlotStatus.BOOKED


def test_race_harness_detects_unsafe_check_then_act(db, park, cardiology):
    """Negative control: the same harness DOES catch the unsafe 'SELECT, then UPDATE' pattern.

    This proves the barrier really produces overlapping attempts, so the exactly-one
    result above is meaningful rather than an artefact of serial execution.
    """
    slot = make_slot(db, park, cardiology, ist(1, 10))

    def unsafe(i: int):
        with db_session.session_factory()() as s:
            if s.get(AppointmentSlot, slot.id).status != SlotStatus.AVAILABLE:
                raise RuntimeError("taken")
            time.sleep(0.05)  # widen the check-to-act window
            s.execute(update(AppointmentSlot).where(AppointmentSlot.id == slot.id).values(status=SlotStatus.BOOKED))
            s.commit()
            return i

    winners = sum(1 for kind, _ in _race(6, unsafe) if kind == "ok")
    assert winners > 1


def test_concurrent_booking_repeated_over_many_slots(db, park, cardiology):
    rounds, n = 10, 4
    patients = [make_user(db, UserRole.PATIENT) for _ in range(n)]
    for r in range(rounds):
        slot = make_slot(db, park, cardiology, ist(2, 9) + timedelta(minutes=30 * r))

        def attempt(i: int, slot_id=slot.id):
            with db_session.session_factory()() as session:
                return book_slot(session, session.get(User, patients[i].id), slot_id).id

        results = _race(n, attempt)
        assert sum(1 for kind, _ in results if kind == "ok") == 1, (r, results)
    db.expire_all()
    per_slot = db.execute(select(Appointment.slot_id, func.count()).group_by(Appointment.slot_id)).all()
    assert len(per_slot) == rounds and all(count == 1 for _, count in per_slot)


def test_concurrent_check_ins_get_unique_sequential_tokens(db, park, cardiology):
    n = 6
    appts = []
    for i in range(n):
        user = make_user(db, UserRole.PATIENT)
        slot = make_slot(db, park, cardiology, ist(0, 10) + timedelta(minutes=10 * i), minutes=10)
        with db_session.session_factory()() as s:
            appts.append((user.id, book_slot(s, s.get(User, user.id), slot.id).id))

    def attempt(i: int):
        user_id, appt_id = appts[i]
        with db_session.session_factory()() as session:
            return check_in(session, session.get(User, user_id), appt_id).token_number

    results = _race(n, attempt)
    assert all(kind == "ok" for kind, _ in results), results
    numbers = sorted(v for _, v in results)
    assert numbers == list(range(1, n + 1))
    db.expire_all()
    assert db.scalar(select(func.count(func.distinct(QueueToken.queue_id)))) == 1


def test_concurrent_duplicate_check_in_for_same_appointment(db, park, cardiology):
    user = make_user(db, UserRole.PATIENT)
    slot = make_slot(db, park, cardiology, ist(0, 10))
    with db_session.session_factory()() as s:
        appt_id = book_slot(s, s.get(User, user.id), slot.id).id

    def attempt(_: int):
        with db_session.session_factory()() as session:
            return check_in(session, session.get(User, user.id), appt_id).token_number

    results = _race(4, attempt)
    assert sum(1 for kind, _ in results if kind == "ok") == 1, results
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(QueueToken)) == 1


# ---------------------------------------------------------------------------
# Real HTTP server, independent clients
# ---------------------------------------------------------------------------


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def live_server(db_url):
    clock.set_now(None)  # the server process runs on real time
    port = _free_port()
    env = {**os.environ, "DATABASE_URL": db_url, "ENVIRONMENT": "test", "LOG_LEVEL": "WARNING"}
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port),
         "--workers", "1", "--log-level", "warning"],
        cwd=BACKEND_DIR, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    base = f"http://127.0.0.1:{port}"
    deadline = time.time() + 30
    while time.time() < deadline:
        try:
            if httpx.get(f"{base}/api/v1/health", timeout=1).status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.2)
    else:
        proc.kill()
        raise RuntimeError(proc.stderr.read().decode(errors="replace") if proc.stderr else "server did not start")
    yield base
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


def test_two_http_clients_race_for_one_slot(live_server, db, park, cardiology):
    rounds = 5
    real_now = datetime.now(timezone.utc)
    patients = [make_user(db, UserRole.PATIENT) for _ in range(2)]
    headers = [auth(p) for p in patients]  # clock is real here
    outcomes = []
    for r in range(rounds):
        slot = make_slot(db, park, cardiology, real_now + timedelta(days=2, minutes=30 * r))
        clients = [httpx.Client(base_url=live_server, timeout=30) for _ in range(2)]
        try:
            results = _race(2, lambda i, sid=slot.id: clients[i].post("/api/v1/appointments", json={"slot_id": sid},
                                                                       headers=headers[i]))
        finally:
            for c in clients:
                c.close()
        statuses = sorted(res.status_code for kind, res in results if kind == "ok")
        outcomes.append(statuses)
        assert statuses == [201, 409], (r, [(k, getattr(v, "text", v)) for k, v in results])
        conflict = next(res for _, res in results if res.status_code == 409).json()
        assert conflict["error"]["code"] == "SLOT_ALREADY_BOOKED"
    db.expire_all()
    per_slot = db.execute(select(Appointment.slot_id, func.count()).where(
        Appointment.status != AppointmentStatus.CANCELLED).group_by(Appointment.slot_id)).all()
    assert len(per_slot) == rounds and all(count == 1 for _, count in per_slot)
