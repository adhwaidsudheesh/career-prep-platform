from __future__ import annotations

from app.core.config import Settings, get_settings
from app.main import app
from tests.conftest import register_and_auth_headers


def test_full_10_question_mock_interview_and_user_isolation(client):
    headers_a = register_and_auth_headers(client, "int_a@example.com", "StrongPass123", "Alice")
    headers_b = register_and_auth_headers(client, "int_b@example.com", "StrongPass123", "Bob")

    # Save profile for User A
    client.post(
        "/api/profile/text",
        headers=headers_a,
        json={
            "resume_text": (
                "Alice\nSkills\nPython, SQL, Docker, FastAPI\n"
                "Projects\nBuilt a FastAPI ML inference service containerized with Docker handling 500 req/s.\n"
                "Built an automated SQL ETL pipeline validating 100K daily rows.\n"
                "Education\nB.Tech Computer Science 2026"
            ),
            "filename": "alice.txt",
        },
    )

    start = client.post(
        "/api/interview/start",
        headers=headers_a,
        json={
            "jd_text": "Data Engineer at Acme\nRequired: Python, SQL, Airflow, Snowflake, Docker.\nBuild reliable ETL pipelines.",
            "mode": "mock",
        },
    )
    assert start.status_code == 201, start.text
    session = start.json()
    session_id = session["id"]
    assert len(session["questions"]) == 10

    # Answer all 10 questions by text
    for idx in range(10):
        ans = client.post(
            f"/api/interview/{session_id}/answer",
            headers=headers_a,
            json={
                "question_index": idx,
                "transcript": (
                    "In my recent project, I encountered unreliable CSV loads causing silent gaps in dashboards. "
                    "I implemented a Python and SQL validation step with Docker and automated tests before publishing tables. "
                    "For example, every run checks row counts and schema types. As a result, manual debugging dropped by 60 percent."
                ),
                "duration_seconds": 35,
                "input_mode": "text",
            },
        )
        assert ans.status_code == 200, ans.text
        assert 0 <= ans.json()["evaluation"]["score"] <= 100

    finished = client.post(f"/api/interview/{session_id}/finish", headers=headers_a)
    assert finished.status_code == 200, finished.text
    report = finished.json()["report"]
    assert report is not None
    assert report["answered_count"] == 10
    assert report["total_questions"] == 10
    assert len(report["top_practice"]) == 3

    # History shows session for A, NOT for B
    assert len(client.get("/api/interview/sessions", headers=headers_a).json()) == 1
    assert client.get("/api/interview/sessions", headers=headers_b).json() == []
    assert client.get(f"/api/interview/{session_id}", headers=headers_b).status_code == 404


def test_oa_recommendations_gate_and_submission_history(client):
    headers = register_and_auth_headers(client, "oa_user@example.com", "StrongPass123", "OA User")

    # Problems recommended from SQL JD put SQL problems at the top
    probs = client.get("/api/oa/problems?jd_text=Data+Analyst+needing+SQL+and+PostgreSQL", headers=headers)
    assert probs.status_code == 200
    items = probs.json()
    assert len(items) == 15
    assert items[0]["language"] == "sql"
    assert items[0]["recommended"] is True
    assert "Not a verified past question" in items[0]["note"]

    # Gate OFF -> 403
    app.dependency_overrides[get_settings] = lambda: Settings(enable_code_runner=False)
    try:
        blocked = client.post("/api/oa/run", headers=headers, json={"slug": "sql-department-spend", "code": "SELECT 1;"})
        assert blocked.status_code == 403
    finally:
        app.dependency_overrides.pop(get_settings, None)

    # Gate ON -> solve a SQL problem and verify submission saved
    app.dependency_overrides[get_settings] = lambda: Settings(enable_code_runner=True)
    try:
        solution_sql = (
            "SELECT dept, SUM(salary) AS total_salary "
            "FROM employees "
            "GROUP BY dept "
            "HAVING SUM(salary) > 120000 "
            "ORDER BY total_salary DESC;"
        )
        sub = client.post("/api/oa/submit", headers=headers, json={"slug": "sql-department-spend", "code": solution_sql})
        assert sub.status_code == 200, sub.text
        body = sub.json()
        assert body["all_passed"] is True
        assert body["passed"] == 2
        assert body["total"] == 2

        history = client.get("/api/oa/submissions", headers=headers)
        assert history.status_code == 200
        assert len(history.json()) == 1
        assert history.json()[0]["problem_slug"] == "sql-department-spend"
    finally:
        app.dependency_overrides.pop(get_settings, None)
