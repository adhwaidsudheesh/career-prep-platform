from __future__ import annotations

from app.core.config import get_settings
from app.services.jd_parser import JDParser
from app.services.skill_extractor import SkillExtractor
from tests.conftest import register_and_auth_headers


SAMPLE_RESUME = """
Aarav Sharma
aarav@example.com
+91 98765 43210
Summary
Computer science graduate focusing on Python, SQL, and data pipelines.
Skills
Python, SQL, Pandas, Scikit-learn, Git, Docker
Internships
Data Analyst Intern, FooCorp (May 2025 - Jul 2025)
Projects
Built a customer churn predictor using Python, Pandas, and Scikit-learn.
Created a FastAPI service backed by PostgreSQL to serve predictions.
Education
B.Tech in Computer Science, 2026
"""


def test_jd_parser_populates_required_skills():
    extractor = SkillExtractor(get_settings().skill_kb_path)
    jd = JDParser(extractor).parse(
        "Backend Engineer at Acme\nRequired: Python, FastAPI, PostgreSQL, Docker, CI/CD, k8s."
    )
    assert "Python" in jd.required_skills
    assert "FastAPI" in jd.required_skills
    assert "PostgreSQL" in jd.required_skills
    assert "Kubernetes" in jd.required_skills
    assert "CI/CD" in jd.required_skills


def test_profile_upload_edit_and_analysis_history(client):
    headers = register_and_auth_headers(client, "aarav@example.com", "StrongPass123", "Aarav")

    # Upload TXT resume
    upload = client.post(
        "/api/profile/upload",
        headers=headers,
        files={"file": ("aarav_resume.txt", SAMPLE_RESUME.encode("utf-8"), "text/plain")},
    )
    assert upload.status_code == 200, upload.text
    prof = upload.json()
    assert prof["has_profile"] is True
    assert "Python" in prof["skills"]
    assert "SQL" in prof["skills"]
    assert prof["effective_level"] == "fresher"
    assert len(prof["fields"]) == 3

    # Edit profile: add AWS and override level
    updated = client.put(
        "/api/profile",
        headers=headers,
        json={"skills": [*prof["skills"], "AWS"], "level_override": "junior", "preferred_region": "Either"},
    )
    assert updated.status_code == 200
    u = updated.json()
    assert "AWS" in u["skills"]
    assert u["effective_level"] == "junior"
    assert u["preferred_region"] == "Either"

    # Run Resume Lab analysis using saved profile
    ana = client.post(
        "/api/analysis",
        headers=headers,
        json={
            "jd_text": "Data Engineer at FinTech\nRequired Qualifications\nPython, SQL, Airflow, dbt, AWS, Docker.\nBuild reliable ETL pipelines."
        },
    )
    assert ana.status_code == 200, ana.text
    res = ana.json()
    assert res["label"] == "AI-generated job fit estimate"
    assert res["db_id"] is not None
    assert any(m["skill"] == "Python" for m in res["matched_skills"])
    assert any(m["skill"] == "Airflow" for m in res["missing_skills"])

    # Verify saved in DB history
    hist = client.get("/api/analysis", headers=headers)
    assert hist.status_code == 200
    assert len(hist.json()) == 1
    assert hist.json()[0]["id"] == res["db_id"]

    fetched = client.get(f"/api/analysis/{res['db_id']}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["overall_score"] == res["overall_score"]
