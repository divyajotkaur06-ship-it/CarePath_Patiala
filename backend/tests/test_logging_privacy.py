import logging

from app.core.logging import JsonFormatter


def test_logs_never_contain_passwords_tokens_or_symptom_text(client, caplog):
    symptom = "unusual-symptom-phrase knee pain when walking"
    password = "super-secret-password-123"
    with caplog.at_level(logging.INFO):
        reg = client.post("/api/v1/auth/register", json={"full_name": "Log Tester", "email": "log@example.com",
                                                         "password": password})
        token = reg.json()["access_token"]
        client.post("/api/v1/auth/login", json={"email": "log@example.com", "password": "wrong-password-1"})
        client.post("/api/v1/guidance", json={"text": symptom}, headers={"Authorization": f"Bearer {token}"})
        client.get("/api/v1/hospitals?q=secretsearchterm")
    formatter = JsonFormatter()
    output = "\n".join(formatter.format(r) for r in caplog.records)
    assert "guidance.evaluated" in output and "auth.login_failed" in output  # events are logged...
    assert password not in output  # ...but never secrets or symptom text
    assert token not in output
    assert "unusual-symptom-phrase" not in output
    assert "secretsearchterm" not in output  # query strings are not logged
    assert "log@example.com" not in output  # failed-login email logged only as a fingerprint
