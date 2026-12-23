from datetime import timedelta

import jwt

from app.core import clock
from app.core.config import get_settings
from app.models import UserRole
from tests.conftest import FROZEN_NOW, TEST_PASSWORD, auth, make_user


def test_register_returns_token_and_patient_role(client):
    r = client.post("/api/v1/auth/register", json={"full_name": "Asha Kaur", "email": "Asha@Example.com",
                                                   "password": "longpassword1"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["user"]["role"] == "PATIENT"
    assert body["user"]["email"] == "asha@example.com"  # normalised
    assert "password" not in r.text and "password_hash" not in r.text
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200 and me.json()["full_name"] == "Asha Kaur"


def test_register_duplicate_email_conflict(client):
    payload = {"full_name": "Asha Kaur", "email": "asha@example.com", "password": "longpassword1"}
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    r = client.post("/api/v1/auth/register", json={**payload, "email": "ASHA@example.com"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "EMAIL_TAKEN"


def test_register_validation(client):
    r = client.post("/api/v1/auth/register", json={"full_name": "A", "email": "not-an-email", "password": "short"})
    assert r.status_code == 422
    fields = {d["field"] for d in r.json()["error"]["details"]}
    assert {"full_name", "email", "password"} <= fields


def test_login_success_and_failure(client, db):
    user = make_user(db, UserRole.PATIENT, email="login@example.com")
    ok = client.post("/api/v1/auth/login", json={"email": "login@example.com", "password": TEST_PASSWORD})
    assert ok.status_code == 200
    assert ok.json()["user"]["id"] == user.id
    bad = client.post("/api/v1/auth/login", json={"email": "login@example.com", "password": "wrong-password"})
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "INVALID_CREDENTIALS"
    unknown = client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "whatever1"})
    assert unknown.status_code == 401
    assert unknown.json()["error"]["message"] == bad.json()["error"]["message"]  # no account enumeration


def test_password_is_hashed_with_argon2(db):
    user = make_user(db, UserRole.PATIENT)
    assert user.password_hash.startswith("$argon2")
    assert TEST_PASSWORD not in user.password_hash


def test_inactive_user_cannot_login_or_use_token(client, db):
    user = make_user(db, UserRole.PATIENT, email="inactive@example.com")
    headers = auth(user)
    user.is_active = False
    db.commit()
    r = client.post("/api/v1/auth/login", json={"email": "inactive@example.com", "password": TEST_PASSWORD})
    assert r.status_code == 403 and r.json()["error"]["code"] == "ACCOUNT_DISABLED"
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 403


def test_invalid_and_tampered_tokens_rejected(client, db):
    user = make_user(db, UserRole.PATIENT)
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-jwt"}).status_code == 401
    forged = jwt.encode({"sub": str(user.id), "role": "ADMIN", "tv": 0, "typ": "access",
                         "iat": int(FROZEN_NOW.timestamp()), "exp": int(FROZEN_NOW.timestamp()) + 600},
                        "attacker-secret-attacker-secret-1234", algorithm="HS256")
    r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {forged}"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "INVALID_TOKEN"


def test_expired_token_rejected(client, db):
    user = make_user(db, UserRole.PATIENT)
    headers = auth(user)
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
    clock.set_now(FROZEN_NOW + timedelta(minutes=get_settings().access_token_expiry_minutes + 1))
    r = client.get("/api/v1/auth/me", headers=headers)
    assert r.status_code == 401 and r.json()["error"]["code"] == "TOKEN_EXPIRED"


def test_logout_revokes_existing_tokens(client, db):
    user = make_user(db, UserRole.PATIENT)
    headers = auth(user)
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_unauthenticated_requests_get_401(client):
    assert client.get("/api/v1/appointments").status_code == 401
    assert client.post("/api/v1/appointments", json={"slot_id": 1}).status_code == 401
    assert client.get("/api/v1/admin/overview").status_code == 401


def test_role_restrictions(client, db, park):
    patient = make_user(db, UserRole.PATIENT)
    staff = make_user(db, UserRole.HOSPITAL_STAFF, [park])
    admin = make_user(db, UserRole.ADMIN)
    assert client.get("/api/v1/admin/overview", headers=auth(patient)).status_code == 403
    assert client.get("/api/v1/admin/overview", headers=auth(staff)).status_code == 403
    assert client.get("/api/v1/admin/overview", headers=auth(admin)).status_code == 200
    # Staff/admin cannot book as patients
    assert client.post("/api/v1/appointments", json={"slot_id": 1}, headers=auth(staff)).status_code == 403
    assert client.post("/api/v1/appointments", json={"slot_id": 1}, headers=auth(admin)).status_code == 403
    # Patient cannot see staff endpoints
    assert client.get(f"/api/v1/staff/hospitals/{park.id}/dashboard", headers=auth(patient)).status_code == 403


def test_profile_update_and_password_change(client, db):
    user = make_user(db, UserRole.PATIENT)
    headers = auth(user)
    r = client.patch("/api/v1/auth/me", json={"full_name": "New Name", "phone": "+91 98765 43210"}, headers=headers)
    assert r.status_code == 200 and r.json()["phone"] == "+91 98765 43210"
    bad = client.post("/api/v1/auth/me/password", json={"current_password": "nope", "new_password": "newpassword1"},
                      headers=headers)
    assert bad.status_code == 401
    ok = client.post("/api/v1/auth/me/password", json={"current_password": TEST_PASSWORD, "new_password": "newpassword1"},
                     headers=headers)
    assert ok.status_code == 204
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401  # old session revoked
