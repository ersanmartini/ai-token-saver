import os
import tempfile

fd, db_path = tempfile.mkstemp(suffix=".db")
os.close(fd)
os.environ["PORTAL_DB"] = db_path

from fastapi.testclient import TestClient

from portal.app.main import app

client = TestClient(app)


def test_login_page_renders():
    r = client.get("/login")
    assert r.status_code == 200
    assert "Sign in" in r.text


def test_dashboard_requires_login():
    r = client.get("/dashboard", follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == "/login"


def test_register_login_flow():
    r = client.post(
        "/register",
        data={"email": "alice@example.com", "name": "Alice", "password": "password123"},
        follow_redirects=False,
    )
    assert r.status_code == 303
    assert "cut_session" in r.cookies
    r = client.get("/dashboard")
    assert r.status_code == 200
    assert "Alice" in r.text


def test_duplicate_register_rejected():
    r = client.post(
        "/register",
        data={"email": "alice@example.com", "name": "Alice", "password": "password123"},
    )
    assert r.status_code == 400


def test_wrong_password_rejected():
    c = TestClient(app)
    r = c.post("/login", data={"email": "alice@example.com", "password": "wrongpass1"})
    assert r.status_code == 401


def test_protected_pages_with_session():
    client.post("/login", data={"email": "alice@example.com", "password": "password123"})
    for path in ["/dashboard", "/analytics", "/features", "/batch", "/alerts", "/billing", "/keys", "/settings"]:
        r = client.get(path)
        assert r.status_code == 200, path


def test_analytics_api_shape():
    client.post("/login", data={"email": "alice@example.com", "password": "password123"})
    r = client.get("/api/analytics")
    assert r.status_code == 200
    data = r.json()
    for key in ["totals", "daily", "per_feature", "per_model"]:
        assert key in data
    for key in ["requests", "spend", "savings", "savings_pct", "cache_hit_rate"]:
        assert key in data["totals"]


def test_feature_toggle():
    client.post("/login", data={"email": "alice@example.com", "password": "password123"})
    r = client.post("/features/toggle", data={"key": "batching", "enabled": "on"}, follow_redirects=False)
    assert r.status_code == 303
    r = client.get("/features")
    assert "Batching agent" in r.text


def test_batch_submit_and_complete():
    client.post("/login", data={"email": "alice@example.com", "password": "password123"})
    client.post("/batch/submit", data={"prompt": "Summarize this report"}, follow_redirects=False)
    r = client.get("/batch")
    assert "Summarize this report" in r.text
    assert "completed" in r.text


def test_plan_switch():
    client.post("/login", data={"email": "alice@example.com", "password": "password123"})
    r = client.post("/billing/plan", data={"plan": "starter"}, follow_redirects=False)
    assert r.status_code == 303
    r = client.get("/billing")
    assert "Current plan" in r.text


def test_api_key_lifecycle_and_usage_ingest():
    client.post("/login", data={"email": "alice@example.com", "password": "password123"})
    r = client.post("/keys/create", data={"label": "ci"}, follow_redirects=False)
    assert r.status_code == 303
    r = client.get("/keys")
    assert "ci" in r.text
    bad = client.post("/api/v1/usage", json={"model": "gpt-4o", "cost": 1.0}, headers={"x-api-key": "cut_live_nope"})
    assert bad.status_code == 401


def test_logout():
    client.post("/login", data={"email": "alice@example.com", "password": "password123"})
    r = client.get("/logout", follow_redirects=False)
    assert r.status_code == 303
    r = client.get("/dashboard", follow_redirects=False)
    assert r.status_code == 303


def test_change_password():
    c = TestClient(app)
    c.post("/login", data={"email": "alice@example.com", "password": "password123"})
    r = c.post("/settings/password", data={"current_password": "password123", "new_password": "newpassword456"})
    assert "Password updated" in r.text
    c2 = TestClient(app)
    r = c2.post("/login", data={"email": "alice@example.com", "password": "newpassword456"}, follow_redirects=False)
    assert r.status_code == 303
