from sqlalchemy import func, select

from app.models import Appointment, AppointmentSlot, AppointmentStatus, SlotStatus
from tests.conftest import auth, ist, make_slot, specialty


def book(client, user, slot_id):
    return client.post("/api/v1/appointments", json={"slot_id": slot_id}, headers=auth(user))


def test_successful_department_booking(client, db, park, cardiology, patient):
    slot = make_slot(db, park, cardiology, ist(1, 10))
    r = book(client, patient, slot.id)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["booking_reference"].startswith("CP-") and len(body["booking_reference"]) == 9
    assert body["status"] == "BOOKED"
    assert body["hospital"]["name"] == "Park Hospital, Patiala"
    assert body["hospital"]["telephone"] == "07448000000"
    assert body["specialty"]["slug"] == "cardiology"
    assert body["doctor"] is None  # department-level booking (Mode A)
    assert body["token"] is None  # tokens are issued at check-in, not at booking
    assert body["can_cancel"] is True and body["can_check_in"] is False and body["check_in_state"] == "NOT_YET"
    assert body["is_demo"] is True and "cancel" in body["cancellation_policy"].lower()
    db.expire_all()
    assert db.get(AppointmentSlot, slot.id).status == SlotStatus.BOOKED


def test_doctor_specific_booking(client, db, park, cardiology, park_staff, patient):
    doctor = client.post("/api/v1/doctors", json={"hospital_id": park.id, "full_name": "Staff Entered Clinician",
                                                  "specialty_ids": [cardiology.id]}, headers=auth(park_staff)).json()
    slot = client.post("/api/v1/slots", json={"hospital_id": park.id, "specialty_id": cardiology.id,
                                              "doctor_id": doctor["id"], "start_at": ist(2, 10).isoformat(),
                                              "end_at": ist(2, 10, 20).isoformat()}, headers=auth(park_staff)).json()
    body = book(client, patient, slot["id"]).json()
    assert body["doctor"]["full_name"] == "Staff Entered Clinician"


def test_invalid_slot(client, patient):
    r = book(client, patient, 999999)
    assert r.status_code == 404 and r.json()["error"]["code"] == "SLOT_NOT_FOUND"


def test_blocked_slot_cannot_be_booked(client, db, park, cardiology, patient):
    slot = make_slot(db, park, cardiology, ist(1, 10), status=SlotStatus.BLOCKED)
    r = book(client, patient, slot.id)
    assert r.status_code == 409 and r.json()["error"]["code"] == "SLOT_UNAVAILABLE"


def test_already_booked_slot_conflict_is_human_readable(client, db, park, cardiology, patient, other_patient):
    slot = make_slot(db, park, cardiology, ist(1, 10))
    assert book(client, patient, slot.id).status_code == 201
    r = book(client, other_patient, slot.id)
    assert r.status_code == 409
    err = r.json()["error"]
    assert err["code"] == "SLOT_ALREADY_BOOKED" and "choose another time" in err["message"]
    assert "Traceback" not in r.text and "sqlalchemy" not in r.text.lower()


def test_past_slot_cannot_be_booked(client, db, park, cardiology, patient):
    slot = make_slot(db, park, cardiology, ist(0, 8))
    r = book(client, patient, slot.id)
    assert r.status_code == 409 and r.json()["error"]["code"] == "SLOT_IN_PAST"


def test_patient_cannot_double_book_same_time(client, db, park, cardiology, patient):
    ortho = specialty(db, "orthopaedics")
    s1 = make_slot(db, park, cardiology, ist(1, 10))
    s2 = make_slot(db, park, ortho, ist(1, 10, 15))
    assert book(client, patient, s1.id).status_code == 201
    r = book(client, patient, s2.id)
    assert r.status_code == 409 and r.json()["error"]["code"] == "PATIENT_TIME_CONFLICT"


def test_cancellation_releases_slot_and_allows_rebooking(client, db, park, cardiology, patient, other_patient):
    slot = make_slot(db, park, cardiology, ist(1, 10))
    appt = book(client, patient, slot.id).json()
    r = client.post(f"/api/v1/appointments/{appt['id']}/cancel", json={"reason": "Plans changed"}, headers=auth(patient))
    assert r.status_code == 200 and r.json()["status"] == "CANCELLED"
    assert r.json()["can_cancel"] is False
    db.expire_all()
    assert db.get(AppointmentSlot, slot.id).status == SlotStatus.AVAILABLE
    again = client.post(f"/api/v1/appointments/{appt['id']}/cancel", headers=auth(patient))
    assert again.status_code == 409
    assert book(client, other_patient, slot.id).status_code == 201  # partial unique index permits a new active booking
    active = db.scalar(select(func.count()).select_from(Appointment).where(
        Appointment.slot_id == slot.id, Appointment.status != AppointmentStatus.CANCELLED))
    assert active == 1


def test_staff_cancellation_blocks_slot_by_default(client, db, park, cardiology, patient, park_staff):
    slot = make_slot(db, park, cardiology, ist(1, 10))
    appt = book(client, patient, slot.id).json()
    r = client.post(f"/api/v1/staff/appointments/{appt['id']}/cancel", json={"reason": "Clinic closed"},
                    headers=auth(park_staff))
    assert r.status_code == 200 and r.json()["status"] == "CANCELLED"
    db.expire_all()
    assert db.get(AppointmentSlot, slot.id).status == SlotStatus.BLOCKED


def test_unauthorised_appointment_access(client, db, park, cardiology, patient, other_patient, rajindra_staff,
                                         park_staff):
    slot = make_slot(db, park, cardiology, ist(1, 10))
    appt = book(client, patient, slot.id).json()
    assert client.get(f"/api/v1/appointments/{appt['id']}", headers=auth(other_patient)).status_code == 403
    assert client.post(f"/api/v1/appointments/{appt['id']}/cancel", headers=auth(other_patient)).status_code == 403
    assert client.get(f"/api/v1/appointments/{appt['id']}", headers=auth(rajindra_staff)).status_code == 403
    staff_view = client.get(f"/api/v1/appointments/{appt['id']}", headers=auth(park_staff))
    assert staff_view.status_code == 200 and staff_view.json()["patient_name"]
    assert client.get(f"/api/v1/appointments/{appt['id']}").status_code == 401
    # patient's own list only contains their appointments
    assert [a["id"] for a in client.get("/api/v1/appointments", headers=auth(patient)).json()] == [appt["id"]]
    assert client.get("/api/v1/appointments", headers=auth(other_patient)).json() == []


def test_upcoming_and_past_scopes(client, db, park, cardiology, patient):
    future = make_slot(db, park, cardiology, ist(1, 10))
    appt = book(client, patient, future.id).json()
    assert [a["id"] for a in client.get("/api/v1/appointments?scope=upcoming", headers=auth(patient)).json()] == [appt["id"]]
    assert client.get("/api/v1/appointments?scope=past", headers=auth(patient)).json() == []
    assert client.get("/api/v1/appointments?scope=bogus", headers=auth(patient)).status_code == 422
