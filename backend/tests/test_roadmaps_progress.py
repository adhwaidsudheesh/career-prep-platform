from __future__ import annotations

from app.core.config import get_settings
from app.main import app
from app.models.db_models import Job
from tests.conftest import register_and_auth_headers


def _seed_sample_jobs(db_session) -> list[Job]:
    rows = [
        Job(
            title="Junior Data Engineer",
            company="Acme Data",
            department="Data Engineering",
            level="Junior",
            min_exp=0,
            region="India",
            work_mode="Remote",
            skills_raw=["SQL", "Python", "Airflow", "ETL"],
            skills_norm=["SQL", "Python", "Airflow", "ETL"],
            apply_url="https://example.com/jobs/de-1",
            source="Data Engineering",
            posting_status="Fresh",
            active=True,
        ),
        Job(
            title="Data Engineer I",
            company="Orbit Analytics",
            department="Data Engineering",
            level="Junior",
            min_exp=1,
            region="India",
            work_mode="Hybrid",
            skills_raw=["SQL", "Python", "Spark"],
            skills_norm=["SQL", "Python", "Spark"],
            apply_url="https://example.com/jobs/de-2",
            source="Data Engineering",
            posting_status="Fresh",
            active=True,
        ),
        Job(
            title="Analytics Engineer",
            company="Pulse Labs",
            department="Data Engineering",
            level="Mid",
            min_exp=2,
            region="Global Remote",
            work_mode="Remote",
            skills_raw=["SQL", "dbt", "Snowflake"],
            skills_norm=["SQL", "dbt", "Snowflake"],
            apply_url="https://example.com/jobs/de-3",
            source="Data Engineering",
            posting_status="Fresh",
            active=True,
        ),
        Job(
            title="Data Platform Intern",
            company="Nova Cloud",
            department="Data Engineering",
            level="Junior",
            min_exp=0,
            region="India",
            work_mode="Onsite",
            skills_raw=["Python", "Docker"],
            skills_norm=["Python", "Docker"],
            apply_url="https://example.com/jobs/de-4",
            source="Data Engineering",
            posting_status="Fresh",
            active=True,
        ),
    ]
    db_session.add_all(rows)
    db_session.commit()
    for r in rows:
        db_session.refresh(r)
    return rows


def test_career_roadmap_uses_real_db_market_percentages(client, db_session):
    _seed_sample_jobs(db_session)
    headers = register_and_auth_headers(client, "de_user@example.com")

    # Upload resume containing Python and SQL
    up = client.post(
        "/api/profile/text",
        json={
            "resume_text": (
                "B.Tech Computer Science 2023-2027. Skills: Python, SQL, Git. "
                "Built an analytics pipeline script reading CSV files into SQLite."
            ),
            "filename": "de_resume.txt",
        },
        headers=headers,
    )
    assert up.status_code == 200, up.text

    resp = client.post(
        "/api/roadmaps/career",
        json={"department": "Data Engineering", "days": 90},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    detail = resp.json()
    plan = detail["plan"]

    assert plan["department"] == "Data Engineering"
    assert plan["days"] == 90
    assert plan["total_department_jobs"] == 4
    assert len(plan["stages"]) == 5

    market = {m["skill"]: m for m in plan["market_skills"]}
    assert market["SQL"]["count"] == 3
    assert market["SQL"]["total_jobs"] == 4
    assert market["SQL"]["pct"] == 75.0
    assert market["SQL"]["has_skill"] is True

    assert market["Python"]["count"] == 3
    assert market["Python"]["pct"] == 75.0
    assert market["Python"]["has_skill"] is True

    assert market["Airflow"]["count"] == 1
    assert market["Airflow"]["pct"] == 25.0
    assert market["Airflow"]["has_skill"] is False


def test_countdown_3_days_vs_30_days_differ(client, db_session):
    jobs = _seed_sample_jobs(db_session)
    headers = register_and_auth_headers(client, "cd_user@example.com")

    client.post(
        "/api/profile/text",
        json={
            "resume_text": "Final year student. Skills: Python, Git. Built CLI data cleaner.",
            "filename": "cd_resume.txt",
        },
        headers=headers,
    )

    r3 = client.post(
        "/api/roadmaps/countdown",
        json={"job_id": jobs[0].id, "days": 3},
        headers=headers,
    )
    assert r3.status_code == 201, r3.text
    p3 = r3.json()["plan"]

    r30 = client.post(
        "/api/roadmaps/countdown",
        json={"job_id": jobs[0].id, "days": 30},
        headers=headers,
    )
    assert r30.status_code == 201, r30.text
    p30 = r30.json()["plan"]

    assert p3["days"] == 3
    assert len(p3["days_plan"]) == 3
    assert "Sprint mode" in p3["strategy"]
    assert p3["mock_count"] == 1
    assert p3["days_plan"][-1]["is_final_day"] is True
    assert "Light revision" in p3["days_plan"][-1]["title"]

    assert p30["days"] == 30
    assert len(p30["days_plan"]) == 30
    assert "Deep prep" in p30["strategy"]
    assert p30["mock_count"] > p3["mock_count"]
    assert p30["days_plan"][-1]["is_final_day"] is True
    assert any("Mini-project milestone" in d["title"] for d in p30["days_plan"])


def test_roadmap_progress_persistence_and_user_isolation(client, db_session):
    _seed_sample_jobs(db_session)
    headers_a = register_and_auth_headers(client, "user_a@example.com")
    headers_b = register_and_auth_headers(client, "user_b@example.com")

    created = client.post(
        "/api/roadmaps/career",
        json={"department": "Data Engineering", "days": 60},
        headers=headers_a,
    )
    assert created.status_code == 201, created.text
    plan_id = created.json()["id"]
    first_item_id = created.json()["plan"]["stages"][0]["items"][0]["id"]

    # Tick first item
    patched = client.patch(
        f"/api/roadmaps/{plan_id}/progress",
        json={"progress": {first_item_id: True}},
        headers=headers_a,
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["done_items"] == 1
    assert patched.json()["progress"][first_item_id] is True

    # Confirm persisted on GET
    fetched = client.get(f"/api/roadmaps/{plan_id}", headers=headers_a)
    assert fetched.status_code == 200
    assert fetched.json()["done_items"] == 1

    # User B cannot read or modify User A's roadmap
    assert client.get(f"/api/roadmaps/{plan_id}", headers=headers_b).status_code == 404
    assert (
        client.patch(
            f"/api/roadmaps/{plan_id}/progress",
            json={"progress": {first_item_id: False}},
            headers=headers_b,
        ).status_code
        == 404
    )
    assert client.get("/api/roadmaps/plans", headers=headers_b).json() == []


def test_full_end_to_end_smoke_and_delete_my_data(client, db_session):
    base_settings = get_settings()
    enabled_settings = base_settings.model_copy(update={"enable_code_runner": True})
    app.dependency_overrides[get_settings] = lambda: enabled_settings

    try:
        jobs = _seed_sample_jobs(db_session)

        # 1. Register
        headers = register_and_auth_headers(client, "e2e@example.com", name="E2E Tester")

        # 2. Upload resume
        up = client.post(
            "/api/profile/text",
            json={
                "resume_text": (
                    "E2E Tester. B.Tech Computer Science 2023-2027. "
                    "Skills: Python, SQL, Docker, FastAPI, Git. "
                    "Project: Built a job analytics API serving SQL queries with Python and FastAPI."
                ),
                "filename": "e2e_resume.txt",
            },
            headers=headers,
        )
        assert up.status_code == 200, up.text
        assert up.json()["has_profile"] is True

        # 3. Ranked jobs
        jobs_resp = client.get("/api/jobs", headers=headers)
        assert jobs_resp.status_code == 200, jobs_resp.text
        assert jobs_resp.json()["total"] == 4
        top_job_id = jobs_resp.json()["items"][0]["id"]

        # 4. Shortlist
        sl = client.post(
            "/api/shortlist",
            json={"job_id": top_job_id, "status": "applied"},
            headers=headers,
        )
        assert sl.status_code in (200, 201), sl.text

        # 5. Resume Lab analysis
        ana = client.post(
            "/api/analysis",
            json={
                "jd_text": (
                    "Junior Data Engineer. Required skills: SQL, Python, Airflow, ETL, Docker. "
                    "Build batch pipelines and maintain reliable warehouses."
                ),
            },
            headers=headers,
        )
        assert ana.status_code == 200, ana.text
        assert ana.json()["overall_score"] >= 0

        # 6. Complete a 10-question mock interview
        started = client.post(
            "/api/interview/start",
            json={"jd_text": "Junior Data Engineer needing Python, SQL, ETL, and Airflow."},
            headers=headers,
        )
        assert started.status_code == 201, started.text
        sess = started.json()
        assert len(sess["questions"]) == 10
        sess_id = sess["id"]

        for idx in range(len(sess["questions"])):
            ans = client.post(
                f"/api/interview/{sess_id}/answer",
                json={
                    "question_index": idx,
                    "transcript": (
                        "In my project I used Python and SQL to process datasets cleanly. "
                        "For example, I validated inputs, measured runtime improvements, and "
                        "documented the tradeoff between simplicity and batch throughput."
                    ),
                    "duration_seconds": 35,
                    "input_mode": "text",
                },
                headers=headers,
            )
            assert ans.status_code == 200, ans.text

        finished = client.post(f"/api/interview/{sess_id}/finish", headers=headers)
        assert finished.status_code == 200, finished.text
        assert finished.json()["overall_score"] is not None

        # 7. Solve a real SQLite OA problem end-to-end
        probs = client.get("/api/oa/problems", headers=headers)
        assert probs.status_code == 200, probs.text
        assert len(probs.json()) == 15

        sql_solution = (
            "SELECT dept, SUM(salary) AS total_salary "
            "FROM employees "
            "GROUP BY dept "
            "HAVING SUM(salary) > 120000 "
            "ORDER BY total_salary DESC;"
        )
        sub = client.post(
            "/api/oa/submit",
            json={"slug": "sql-department-spend", "code": sql_solution},
            headers=headers,
        )
        assert sub.status_code == 200, sub.text
        assert sub.json()["total"] > 0
        assert sub.json()["passed"] == sub.json()["total"]

        # 8. Create Career Path & Countdown roadmaps + tick progress
        cr = client.post(
            "/api/roadmaps/career",
            json={"department": "Data Engineering", "days": 30},
            headers=headers,
        )
        assert cr.status_code == 201, cr.text
        cr_id = cr.json()["id"]
        first_id = cr.json()["plan"]["stages"][0]["items"][0]["id"]
        client.patch(
            f"/api/roadmaps/{cr_id}/progress",
            json={"progress": {first_id: True}},
            headers=headers,
        )

        cd = client.post(
            "/api/roadmaps/countdown",
            json={"job_id": jobs[0].id, "days": 7},
            headers=headers,
        )
        assert cd.status_code == 201, cd.text

        # 9. Verify progress summary
        prog = client.get("/api/progress/summary", headers=headers)
        assert prog.status_code == 200, prog.text
        summary = prog.json()
        assert summary["profile"]["has_profile"] is True
        assert summary["shortlist"]["by_status"]["applied"] == 1
        assert summary["analyses"]["count"] == 1
        assert summary["interviews"]["completed_sessions"] == 1
        assert len(summary["interviews"]["trend"]) == 1
        assert len(summary["roadmaps"]) == 2
        assert summary["oa"]["total_submissions"] == 1
        assert summary["oa"]["unique_solved"] == 1

        # 10. Delete my data
        deleted = client.delete("/api/profile/me", headers=headers)
        assert deleted.status_code == 200, deleted.text
        assert deleted.json()["deleted"] is True

        # Auth token no longer resolves to a user
        assert client.get("/api/auth/me", headers=headers).status_code == 401
    finally:
        app.dependency_overrides.pop(get_settings, None)
