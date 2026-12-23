from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect

from app.db.base import Base
from app.db.session import make_engine
from app.models import UserRole
from tests.conftest import TEST_PASSWORD, auth, ist, make_slot, make_user

BACKEND_DIR = Path(__file__).resolve().parents[1]


def test_alembic_upgrade_creates_schema_matching_models(tmp_path):
    url = f"sqlite:///{(tmp_path / 'migrated.db').as_posix()}"
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.cmd_opts = type("opts", (), {"x": [f"db_url={url}"]})()
    command.upgrade(cfg, "head")
    engine = make_engine(url)
    try:
        tables = set(inspect(engine).get_table_names())
        assert {"users", "hospitals", "specialties", "hospital_specialties", "doctors", "appointment_slots",
                "appointments", "queue_days", "queue_tokens", "import_runs", "import_warnings"} <= tables
        indexes = {ix["name"]: ix for ix in inspect(engine).get_indexes("appointments")}
        assert indexes["uq_appointments_active_slot"]["unique"]
        with engine.connect() as conn:
            diffs = compare_metadata(MigrationContext.configure(conn), Base.metadata)
        assert diffs == [], diffs
    finally:
        engine.dispose()


def test_admin_overview_uses_real_counts(client, db, park, cardiology, admin):
    make_slot(db, park, cardiology, ist(1, 10))
    body = client.get("/api/v1/admin/overview", headers=auth(admin)).json()
    assert body["hospitals_total"] == 74
    assert body["hospitals_by_category"] == {"Government": 6, "Private": 67, "Unknown": 1}
    assert body["hospitals_with_source_url"] == 19
    assert body["specialties_linked"] == 30
    assert body["open_future_slots"] == 1
    assert body["latest_import"]["summary"]["hospitals_in_file"] == 74


def test_admin_creates_staff_who_can_then_log_in(client, db, park, admin):
    r = client.post("/api/v1/admin/users", headers=auth(admin), json={
        "email": "new.staff@example.com", "full_name": "New Staff", "password": "a-long-password",
        "role": "HOSPITAL_STAFF", "hospital_ids": [park.id]})
    assert r.status_code == 201, r.text
    assert r.json()["hospitals"] == [{"id": park.id, "name": park.name}]
    login = client.post("/api/v1/auth/login", json={"email": "new.staff@example.com", "password": "a-long-password"})
    assert login.status_code == 200 and login.json()["user"]["hospitals"][0]["id"] == park.id
    no_hospital = client.post("/api/v1/admin/users", headers=auth(admin), json={
        "email": "x@example.com", "full_name": "No Hospital", "password": "a-long-password", "role": "HOSPITAL_STAFF"})
    assert no_hospital.status_code == 422


def test_admin_deactivation_revokes_access(client, db, admin, park):
    staff = make_user(db, UserRole.HOSPITAL_STAFF, [park])
    headers = auth(staff)
    assert client.get("/api/v1/staff/hospitals", headers=headers).status_code == 200
    r = client.patch(f"/api/v1/admin/users/{staff.id}", json={"is_active": False}, headers=auth(admin))
    assert r.status_code == 200 and r.json()["is_active"] is False
    assert client.get("/api/v1/staff/hospitals", headers=headers).status_code in (401, 403)
    assert client.post("/api/v1/auth/login", json={"email": staff.email, "password": TEST_PASSWORD}).status_code == 403


def test_admin_hospital_edit_and_specialty_link(client, db, admin, park):
    r = client.patch(f"/api/v1/admin/hospitals/{park.id}", headers=auth(admin),
                     json={"telephone": "0175-0000000", "verification_source_url": "not a url"})
    assert r.status_code == 422
    r = client.patch(f"/api/v1/admin/hospitals/{park.id}", headers=auth(admin), json={"telephone": "0175-0000000"})
    assert r.status_code == 200 and r.json()["telephone"] == "0175-0000000"
    assert r.json()["manually_edited_at"] is not None
    specs = {s["slug"]: s for s in client.get("/api/v1/specialties").json()}
    r = client.post(f"/api/v1/admin/hospitals/{park.id}/specialties", headers=auth(admin),
                    json={"specialty_id": specs["dermatology"]["id"]})
    assert r.status_code == 201
    dep = next(d for d in r.json()["departments"] if d["slug"] == "dermatology")
    assert dep["link_source"] == "ADMIN"
    raw = client.get(f"/api/v1/admin/hospitals/{park.id}/source-record", headers=auth(admin)).json()
    assert raw["raw_record"]["Hospital Name"]["value"] == "Park Hospital, Patiala"


def test_admin_import_rerun_and_audit(client, admin, patient):
    r = client.post("/api/v1/admin/import", headers=auth(admin))
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "SUCCESS" and body["summary"]["hospitals_created"] == 0
    assert any(w["code"] == "INVALID_CATEGORY" for w in body["warnings"])
    runs = client.get("/api/v1/admin/import/runs", headers=auth(admin)).json()
    assert len(runs) >= 2
    assert client.post("/api/v1/admin/import", headers=auth(patient)).status_code == 403


def test_admin_specialty_management(client, admin):
    r = client.post("/api/v1/admin/specialties", headers=auth(admin), json={"name": "Sports Medicine"})
    assert r.status_code == 201 and r.json()["slug"] == "sports-medicine" and r.json()["hospital_count"] == 0
    dup = client.post("/api/v1/admin/specialties", headers=auth(admin), json={"name": "sports medicine"})
    assert dup.status_code == 409
    upd = client.patch(f"/api/v1/admin/specialties/{r.json()['id']}", headers=auth(admin), json={"is_active": False})
    assert upd.json()["is_active"] is False


def test_admin_appointments_list_contains_no_symptom_text(client, db, admin, patient, park, cardiology):
    slot = make_slot(db, park, cardiology, ist(1, 10))
    client.post("/api/v1/guidance", json={"text": "I have knee pain"})
    client.post("/api/v1/appointments", json={"slot_id": slot.id}, headers=auth(patient))
    body = client.get("/api/v1/admin/appointments", headers=auth(admin)).json()
    assert body["total"] == 1
    assert "knee" not in str(body).lower()
