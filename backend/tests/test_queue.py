from datetime import timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from app.core import clock
from app.models import QueueToken, TokenStatus, UserRole
from tests.conftest import FROZEN_NOW, auth, ist, make_slot, make_user


def book(client, user, slot):
    r = client.post("/api/v1/appointments", json={"slot_id": slot.id}, headers=auth(user))
    assert r.status_code == 201, r.text
    return r.json()


def check_in(client, user, appt_id):
    return client.post("/api/v1/checkin", json={"appointment_id": appt_id}, headers=auth(user))


@pytest.fixture
def today_bookings(client, db, park, cardiology):
    """Three patients booked into today's cardiology slots (10:00, 10:30, 11:00 IST)."""
    out = []
    for i, minute in enumerate((0, 30, 60)):
        user = make_user(db, UserRole.PATIENT)
        slot = make_slot(db, park, cardiology, ist(0, 10) + timedelta(minutes=minute))
        out.append((user, book(client, user, slot)))
    return out


def test_same_day_check_in_issues_token(client, today_bookings):
    user, appt = today_bookings[0]
    r = check_in(client, user, appt["id"])
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["token_number"] == 1 and body["token_status"] == "WAITING"
    assert body["waiting_ahead"] == 0 and body["now_serving"] is None
    assert body["queue"]["specialty"]["slug"] == "cardiology"
    assert body["queue"]["service_date"] == ist(0, 0).date().isoformat()
    detail = client.get(f"/api/v1/appointments/{appt['id']}", headers=auth(user)).json()
    assert detail["status"] == "CHECKED_IN" and detail["token"]["token_number"] == 1


def test_wrong_day_check_in_rejected(client, db, park, cardiology, patient):
    slot = make_slot(db, park, cardiology, ist(1, 10))
    appt = book(client, patient, slot)
    r = check_in(client, patient, appt["id"])
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "CHECK_IN_NOT_TODAY"
    assert r.json()["error"]["details"]["appointment_date"] == ist(1, 0).date().isoformat()
    # Next day it works
    clock.set_now(FROZEN_NOW + timedelta(days=1))
    assert check_in(client, patient, appt["id"]).status_code == 201


def test_check_in_closes_after_grace(client, db, park, cardiology, patient):
    slot = make_slot(db, park, cardiology, ist(0, 10))
    appt = book(client, patient, slot)
    clock.set_now(ist(0, 12))  # slot ended 10:30, grace 60 min
    r = check_in(client, patient, appt["id"])
    assert r.status_code == 409 and r.json()["error"]["code"] == "CHECK_IN_CLOSED"


def test_double_check_in_rejected(client, today_bookings):
    user, appt = today_bookings[0]
    assert check_in(client, user, appt["id"]).status_code == 201
    r = check_in(client, user, appt["id"])
    assert r.status_code == 409 and r.json()["error"]["code"] == "ALREADY_CHECKED_IN"


def test_cannot_check_in_someone_elses_or_cancelled_appointment(client, today_bookings):
    (u1, a1), (u2, _), _ = today_bookings
    assert check_in(client, u2, a1["id"]).status_code == 403
    client.post(f"/api/v1/appointments/{a1['id']}/cancel", headers=auth(u1))
    r = check_in(client, u1, a1["id"])
    assert r.status_code == 409 and r.json()["error"]["code"] == "NOT_CHECKABLE"


def test_tokens_unique_and_queue_order_is_check_in_order(client, today_bookings):
    # Check in out of appointment order: third, first, second
    order = [2, 0, 1]
    numbers = []
    for idx in order:
        user, appt = today_bookings[idx]
        numbers.append(check_in(client, user, appt["id"]).json()["token_number"])
    assert numbers == [1, 2, 3]
    u_second, a_second = today_bookings[1]
    status = client.get(f"/api/v1/queues/appointments/{a_second['id']}", headers=auth(u_second)).json()
    assert status["token_number"] == 3 and status["waiting_ahead"] == 2 and status["waiting_total"] == 3


def test_token_uniqueness_enforced_by_database(db, client, today_bookings):
    (u1, a1), (u2, a2), _ = today_bookings
    t1 = check_in(client, u1, a1["id"]).json()
    token = db.query(QueueToken).filter_by(appointment_id=a1["id"]).one()
    db.add(QueueToken(queue_id=token.queue_id, appointment_id=a2["id"], token_number=t1["token_number"],
                      status=TokenStatus.WAITING, checked_in_at=FROZEN_NOW))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_staff_queue_management(client, today_bookings, park, park_staff, rajindra_staff):
    for user, appt in today_bookings:
        check_in(client, user, appt["id"])
    h = auth(park_staff)
    queues = client.get("/api/v1/queues", params={"hospital_id": park.id}, headers=h).json()
    assert len(queues) == 1
    q = queues[0]
    assert [t["token_number"] for t in q["tokens"]] == [1, 2, 3] and q["counts"]["WAITING"] == 3

    # Unrelated staff and patients cannot touch the queue
    assert client.post(f"/api/v1/queues/{q['id']}/call-next", headers=auth(rajindra_staff)).status_code == 403
    assert client.post(f"/api/v1/queues/{q['id']}/call-next", headers=auth(today_bookings[0][0])).status_code == 403
    assert client.get("/api/v1/queues", params={"hospital_id": park.id}, headers=auth(rajindra_staff)).status_code == 403

    called = client.post(f"/api/v1/queues/{q['id']}/call-next", headers=h).json()
    assert called["token_number"] == 1 and called["status"] == "CALLED"
    busy = client.post(f"/api/v1/queues/{q['id']}/call-next", headers=h)
    assert busy.status_code == 409 and busy.json()["error"]["code"] == "TOKEN_IN_PROGRESS"

    u2, a2 = today_bookings[1]
    view = client.get(f"/api/v1/queues/appointments/{a2['id']}", headers=auth(u2)).json()
    assert view["now_serving"] == 1 and view["waiting_ahead"] == 0

    assert client.post(f"/api/v1/queues/tokens/{called['id']}/complete", headers=h).json()["status"] == "COMPLETED"
    u1, a1 = today_bookings[0]
    assert client.get(f"/api/v1/appointments/{a1['id']}", headers=auth(u1)).json()["status"] == "COMPLETED"

    second = client.post(f"/api/v1/queues/{q['id']}/call-next", headers=h).json()
    assert second["token_number"] == 2
    skipped = client.post(f"/api/v1/queues/tokens/{second['id']}/skip", headers=h).json()
    assert skipped["status"] == "SKIPPED"
    assert client.get(f"/api/v1/appointments/{a2['id']}", headers=auth(u2)).json()["status"] == "NO_SHOW"
    assert client.post(f"/api/v1/queues/tokens/{second['id']}/complete", headers=h).status_code == 409

    third = client.post(f"/api/v1/queues/{q['id']}/call-next", headers=h).json()
    assert third["token_number"] == 3
    client.post(f"/api/v1/queues/tokens/{third['id']}/complete", headers=h)
    empty = client.post(f"/api/v1/queues/{q['id']}/call-next", headers=h)
    assert empty.status_code == 409 and empty.json()["error"]["code"] == "QUEUE_EMPTY"

    dash = client.get(f"/api/v1/staff/hospitals/{park.id}/dashboard", headers=h).json()
    assert dash["appointments_total"] == 3 and dash["appointments_by_status"]["COMPLETED"] == 2
    assert dash["appointments_by_status"]["NO_SHOW"] == 1


def test_staff_can_check_in_on_behalf_and_mark_no_show(client, db, park, cardiology, park_staff, rajindra_staff):
    p1, p2 = make_user(db, UserRole.PATIENT), make_user(db, UserRole.PATIENT)
    a1 = book(client, p1, make_slot(db, park, cardiology, ist(0, 10)))
    a2 = book(client, p2, make_slot(db, park, cardiology, ist(0, 10, 30)))
    assert check_in(client, rajindra_staff, a1["id"]).status_code == 403
    r = check_in(client, park_staff, a1["id"])
    assert r.status_code == 201 and r.json()["token_number"] == 1
    early = client.post(f"/api/v1/staff/appointments/{a2['id']}/no-show", headers=auth(park_staff))
    assert early.status_code == 409  # not started yet
    clock.set_now(ist(0, 10, 45))
    r = client.post(f"/api/v1/staff/appointments/{a2['id']}/no-show", headers=auth(park_staff))
    assert r.status_code == 200 and r.json()["status"] == "NO_SHOW"


def test_queue_status_before_check_in_is_404(client, db, park, cardiology, patient):
    appt = book(client, patient, make_slot(db, park, cardiology, ist(0, 10)))
    r = client.get(f"/api/v1/queues/appointments/{appt['id']}", headers=auth(patient))
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_CHECKED_IN"


def test_doctor_scoped_queue_is_separate(client, db, park, cardiology, park_staff):
    doctor = client.post("/api/v1/doctors", json={"hospital_id": park.id, "full_name": "Queue Clinician",
                                                  "specialty_ids": [cardiology.id]}, headers=auth(park_staff)).json()
    dept_user, doc_user = make_user(db, UserRole.PATIENT), make_user(db, UserRole.PATIENT)
    a_dept = book(client, dept_user, make_slot(db, park, cardiology, ist(0, 10)))
    a_doc = book(client, doc_user, make_slot(db, park, cardiology, ist(0, 10), doctor_id=doctor["id"]))
    t1 = check_in(client, dept_user, a_dept["id"]).json()
    t2 = check_in(client, doc_user, a_doc["id"]).json()
    assert t1["queue"]["id"] != t2["queue"]["id"]
    assert t1["token_number"] == 1 and t2["token_number"] == 1
    assert t2["queue"]["doctor"]["full_name"] == "Queue Clinician"
