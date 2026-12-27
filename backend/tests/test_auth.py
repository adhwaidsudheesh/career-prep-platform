from __future__ import annotations

import jwt
from app.core.config import get_settings
from tests.conftest import register_and_auth_headers


def test_health_is_public(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["skills_kb_count"] >= 90


def test_protected_routes_require_auth(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/profile").status_code == 401
    assert client.get("/api/jobs/matches").status_code == 401
    assert client.get("/api/analysis").status_code == 401
    assert client.get("/api/shortlist").status_code == 401


def test_register_login_remember_me_expiry(client):
    headers = register_and_auth_headers(client, "alice@example.com", "Secret1234", "Alice")
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    # Login without remember_me -> ~1 day expiry
    short_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "Secret1234", "remember_me": False},
    )
    assert short_login.status_code == 200
    settings = get_settings()
    short_payload = jwt.decode(short_login.json()["access_token"], settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    short_ttl = short_payload["exp"] - short_payload["iat"]
    assert 23 * 3600 <= short_ttl <= 25 * 3600

    # Login with remember_me -> ~30 day expiry
    long_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "Secret1234", "remember_me": True},
    )
    assert long_login.status_code == 200
    long_payload = jwt.decode(long_login.json()["access_token"], settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    long_ttl = long_payload["exp"] - long_payload["iat"]
    assert 29 * 86400 <= long_ttl <= 31 * 86400


def test_short_password_rejected(client):
    resp = client.post("/api/auth/register", json={"email": "short@example.com", "password": "123", "name": "Short"})
    assert resp.status_code == 422


def test_login_rate_limiting(client):
    register_and_auth_headers(client, "bob@example.com", "GoodPass123", "Bob")
    for _ in range(10):
        r = client.post("/api/auth/login", json={"email": "bob@example.com", "password": "WrongPassword"})
        assert r.status_code == 401
    blocked = client.post("/api/auth/login", json={"email": "bob@example.com", "password": "WrongPassword"})
    assert blocked.status_code == 429


def test_user_isolation_analyses_and_shortlist(client, db_session):
    from app.models.db_models import Job

    job = Job(
        title="Junior Data Analyst",
        company="Acme Analytics",
        department="Data Analytics",
        level="Junior/Fresher",
        region="India",
        skills_raw=["python", "sql"],
        skills_norm=["Python", "SQL"],
        posting_status="Fresh",
        apply_url="https://example.com/jobs/isolation-1",
        active=True,
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)

    headers_a = register_and_auth_headers(client, "usera@example.com", "Password123", "User A")
    headers_b = register_and_auth_headers(client, "userb@example.com", "Password123", "User B")

    # User A creates an analysis and shortlist entry
    ana = client.post(
        "/api/analysis",
        headers=headers_a,
        json={
            "resume_text": "User A\nSkills\nPython, SQL, Pandas\nProjects\nBuilt a sales analytics dashboard using SQL and Pandas.",
            "jd_text": "Data Analyst\nRequired: Python, SQL, Tableau, experience building dashboards.",
        },
    )
    assert ana.status_code == 200
    ana_id = ana.json()["db_id"]

    sl = client.post("/api/shortlist", headers=headers_a, json={"job_id": job.id, "status": "saved"})
    assert sl.status_code == 201
    sl_id = sl.json()["id"]

    # User B cannot read User A's analysis or modify/delete User A's shortlist
    assert client.get(f"/api/analysis/{ana_id}", headers=headers_b).status_code == 404
    assert client.get("/api/analysis", headers=headers_b).json() == []
    assert client.get("/api/shortlist", headers=headers_b).json() == []
    assert client.patch(f"/api/shortlist/{sl_id}", headers=headers_b, json={"status": "applied"}).status_code == 404
    assert client.delete(f"/api/shortlist/{sl_id}", headers=headers_b).status_code == 404
