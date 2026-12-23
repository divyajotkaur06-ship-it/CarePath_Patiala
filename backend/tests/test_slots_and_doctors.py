from datetime import date, datetime

from app.models import SlotStatus, UserRole
from tests.conftest import auth, ist, make_slot, make_user, specialty


def slot_payload(hospital, spec, day=1, hour=10, minutes=30, doctor_id=None):
    start = ist(day, hour)
    return {"hospital_id": hospital.id, "specialty_id": spec.id, "doctor_id": doctor_id,
            "start_at": start.isoformat(), "end_at": ist(day, hour, minutes).isoformat() if minutes < 60 else
            ist(day, hour + minutes // 60).isoformat()}


def test_staff_can_create_slot_for_assigned_hospital(client, park, cardiology, park_staff):
    r = client.post("/api/v1/slots", json=slot_payload(park, cardiology), headers=auth(park_staff))
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "AVAILABLE" and body["capacity"] == 1 and body["doctor"] is None
    assert body["is_demo"] is True  # demo mode is on outside production


def test_staff_cannot_create_slot_for_unrelated_hospital(client, rajindra, db, park_staff):
    gm = specialty(db, "general-medicine")
    r = client.post("/api/v1/slots", json=slot_payload(rajindra, gm), headers=auth(park_staff))
    assert r.status_code == 403 and r.json()["error"]["code"] == "HOSPITAL_ACCESS_DENIED"


def test_patient_and_anonymous_cannot_create_slots(client, park, cardiology, patient):
    assert client.post("/api/v1/slots", json=slot_payload(park, cardiology), headers=auth(patient)).status_code == 403
    assert client.post("/api/v1/slots", json=slot_payload(park, cardiology)).status_code == 401


def test_admin_can_create_slot_anywhere(client, rajindra, db, admin):
    gm = specialty(db, "general-medicine")
    assert client.post("/api/v1/slots", json=slot_payload(rajindra, gm), headers=auth(admin)).status_code == 201


def test_slot_validation(client, park, cardiology, park_staff, db):
    h = auth(park_staff)
    past = slot_payload(park, cardiology, day=-1)
    assert client.post("/api/v1/slots", json=past, headers=h).json()["error"]["code"] == "SLOT_IN_PAST"
    backwards = slot_payload(park, cardiology)
    backwards["end_at"], backwards["start_at"] = backwards["start_at"], backwards["end_at"]
    r = client.post("/api/v1/slots", json=backwards, headers=h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_TIME_RANGE"
    dentistry = specialty(db, "dentistry")  # Park Hospital does not list dentistry
    r = client.post("/api/v1/slots", json=slot_payload(park, dentistry), headers=h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "SPECIALTY_NOT_AT_HOSPITAL"
    critical = specialty(db, "critical-care")  # listed but not bookable
    r = client.post("/api/v1/slots", json=slot_payload(park, critical), headers=h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "SPECIALTY_NOT_BOOKABLE"


def test_duplicate_slot_rejected(client, park, cardiology, park_staff):
    h = auth(park_staff)
    assert client.post("/api/v1/slots", json=slot_payload(park, cardiology), headers=h).status_code == 201
    r = client.post("/api/v1/slots", json=slot_payload(park, cardiology), headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "DUPLICATE_SLOT"


def test_doctor_workflow_and_overlap_prevention(client, park, cardiology, park_staff, db):
    h = auth(park_staff)
    r = client.post("/api/v1/doctors", json={"hospital_id": park.id, "full_name": "Test Clinician",
                                             "qualification": "MD", "specialty_ids": [cardiology.id]}, headers=h)
    assert r.status_code == 201, r.text
    doctor = r.json()
    assert doctor["specialties"][0]["slug"] == "cardiology"
    assert client.post("/api/v1/slots", json=slot_payload(park, cardiology, hour=10, doctor_id=doctor["id"]),
                       headers=h).status_code == 201
    overlapping = slot_payload(park, cardiology, hour=10, doctor_id=doctor["id"])
    overlapping["start_at"] = ist(1, 10, 15).isoformat()
    overlapping["end_at"] = ist(1, 10, 45).isoformat()
    r = client.post("/api/v1/slots", json=overlapping, headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "DOCTOR_OVERLAP"
    # Doctor with a specialty the hospital does not list is rejected
    dentistry = specialty(db, "dentistry")
    r = client.post("/api/v1/doctors", json={"hospital_id": park.id, "full_name": "Other Person",
                                             "specialty_ids": [dentistry.id]}, headers=h)
    assert r.status_code == 422
    # Public listing shows the real (staff-entered) doctor
    listed = client.get("/api/v1/doctors", params={"hospital_id": park.id}).json()
    assert [d["full_name"] for d in listed] == ["Test Clinician"]
    # Deactivation blocks the doctor's future open slots
    r = client.patch(f"/api/v1/doctors/{doctor['id']}", json={"is_active": False}, headers=h)
    assert r.status_code == 200 and r.json()["blocked_future_slots"] == 1
    assert client.get("/api/v1/doctors", params={"hospital_id": park.id}).json() == []


def test_staff_cannot_manage_doctor_of_other_hospital(client, park, cardiology, park_staff, rajindra_staff):
    doctor = client.post("/api/v1/doctors", json={"hospital_id": park.id, "full_name": "Test Clinician",
                                                  "specialty_ids": [cardiology.id]}, headers=auth(park_staff)).json()
    r = client.patch(f"/api/v1/doctors/{doctor['id']}", json={"is_active": False}, headers=auth(rajindra_staff))
    assert r.status_code == 403


def test_bulk_create_skips_duplicates(client, park, cardiology, park_staff):
    h = auth(park_staff)
    body = {"hospital_id": park.id, "specialty_id": cardiology.id, "date": ist(1, 0).date().isoformat(),
            "start_time": "10:00", "end_time": "12:00", "duration_minutes": 30}
    r1 = client.post("/api/v1/slots/bulk", json=body, headers=h)
    assert r1.status_code == 201 and len(r1.json()["created"]) == 4
    r2 = client.post("/api/v1/slots/bulk", json=body, headers=h).json()
    assert r2["created"] == [] and {s["reason"] for s in r2["skipped"]} == {"DUPLICATE_SLOT"}


def test_bulk_create_today_skips_past_times(client, park, cardiology, park_staff):
    # Frozen now is 09:00 IST. Candidates 08:00, 08:30, 09:00 are not in the future; only 09:30 is created.
    body = {"hospital_id": park.id, "specialty_id": cardiology.id, "date": ist(0, 0).date().isoformat(),
            "start_time": "08:00", "end_time": "10:00", "duration_minutes": 30}
    r = client.post("/api/v1/slots/bulk", json=body, headers=auth(park_staff)).json()
    assert len(r["created"]) == 1 and len(r["skipped"]) == 3


def test_edit_block_unblock_cancel(client, db, park, cardiology, park_staff, rajindra_staff):
    h = auth(park_staff)
    slot = client.post("/api/v1/slots", json=slot_payload(park, cardiology), headers=h).json()
    r = client.patch(f"/api/v1/slots/{slot['id']}", json={"start_at": ist(1, 11).isoformat(),
                                                           "end_at": ist(1, 11, 30).isoformat()}, headers=h)
    assert r.status_code == 200
    assert datetime.fromisoformat(r.json()["start_at"]) == ist(1, 11)
    # Staff from hospital B cannot edit hospital A's slot
    assert client.patch(f"/api/v1/slots/{slot['id']}", json={"note": "x"}, headers=auth(rajindra_staff)).status_code == 403
    assert client.post(f"/api/v1/slots/{slot['id']}/block", headers=auth(rajindra_staff)).status_code == 403
    assert client.post(f"/api/v1/slots/{slot['id']}/block", headers=h).json()["status"] == "BLOCKED"
    assert client.post(f"/api/v1/slots/{slot['id']}/block", headers=h).status_code == 409
    assert client.post(f"/api/v1/slots/{slot['id']}/unblock", headers=h).json()["status"] == "AVAILABLE"
    assert client.post(f"/api/v1/slots/{slot['id']}/cancel", headers=h).json()["status"] == "CANCELLED"
    assert client.post(f"/api/v1/slots/{slot['id']}/explode", headers=h).status_code == 400


def test_booked_slot_cannot_be_edited_or_cancelled(client, db, park, cardiology, park_staff, patient):
    slot = make_slot(db, park, cardiology, ist(1, 10))
    assert client.post("/api/v1/appointments", json={"slot_id": slot.id}, headers=auth(patient)).status_code == 201
    h = auth(park_staff)
    r = client.patch(f"/api/v1/slots/{slot.id}", json={"note": "moved"}, headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "SLOT_NOT_EDITABLE"
    r = client.post(f"/api/v1/slots/{slot.id}/cancel", headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "SLOT_BOOKED"


def test_public_slot_listing_only_future_available(client, db, park, cardiology):
    make_slot(db, park, cardiology, ist(1, 10))
    make_slot(db, park, cardiology, ist(1, 11), status=SlotStatus.BLOCKED)
    make_slot(db, park, cardiology, ist(0, 8))  # already past (now = 09:00)
    slots = client.get("/api/v1/slots", params={"hospital_id": park.id, "specialty_id": cardiology.id}).json()
    assert len(slots) == 1 and slots[0]["status"] == "AVAILABLE"
    day = ist(1, 0).date().isoformat()
    assert len(client.get("/api/v1/slots", params={"hospital_id": park.id, "date_from": day, "date_to": day}).json()) == 1
    assert client.get("/api/v1/slots", params={"hospital_id": park.id, "date_from": date(2030, 1, 1).isoformat()}).json() == []


def test_empty_slot_state_for_department(client, db, park):
    detail = client.get(f"/api/v1/hospitals/{park.id}").json()
    assert all(d["available_slot_count"] == 0 and d["next_available_at"] is None for d in detail["departments"])


def test_staff_lists_are_scoped(client, db, park, rajindra, park_staff):
    h = auth(park_staff)
    assert client.get(f"/api/v1/staff/hospitals/{park.id}/slots", headers=h).status_code == 200
    assert client.get(f"/api/v1/staff/hospitals/{rajindra.id}/slots", headers=h).status_code == 403
    assert client.get(f"/api/v1/staff/hospitals/{rajindra.id}/dashboard", headers=h).status_code == 403
    assert [x["id"] for x in client.get("/api/v1/staff/hospitals", headers=h).json()] == [park.id]
    other = make_user(db, UserRole.HOSPITAL_STAFF, [])
    assert client.get("/api/v1/staff/hospitals", headers=auth(other)).json() == []
