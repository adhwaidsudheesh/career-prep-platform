from __future__ import annotations

from app.core.config import get_settings
from app.models.db_models import Job
from app.services.job_matcher import rank_jobs
from app.services.profile_service import infer_top_fields
from app.services.skill_extractor import SkillExtractor


def test_fresher_python_sql_ranks_junior_data_above_senior_devops(db_session):
    jobs = [
        Job(
            title="Junior Data Analyst",
            company="InsightCo",
            department="Data Analytics",
            level="Junior/Fresher",
            min_exp=0,
            region="India",
            skills_raw=["python", "sql", "pandas", "tableau"],
            skills_norm=["Python", "SQL", "Pandas", "Data Visualization"],
            posting_status="Fresh",
            apply_url="https://example.com/da-jr",
            active=True,
        ),
        Job(
            title="Junior Data Scientist",
            company="ModelLabs",
            department="Data Science",
            level="Junior/Fresher",
            min_exp=1,
            region="India + Global Remote",
            skills_raw=["python", "sql", "pandas", "scikit-learn"],
            skills_norm=["Python", "SQL", "Pandas", "Scikit-learn"],
            posting_status="Fresh",
            apply_url="https://example.com/ds-jr",
            active=True,
        ),
        Job(
            title="Senior DevOps Engineer",
            company="InfraCorp",
            department="DevOps",
            level="Senior",
            min_exp=5,
            region="Global Remote",
            skills_raw=["kubernetes", "terraform", "ansible", "aws"],
            skills_norm=["Kubernetes", "Terraform", "Ansible", "AWS"],
            posting_status="Fresh",
            apply_url="https://example.com/devops-sr",
            active=True,
        ),
        Job(
            title="Backend Engineer (Stretch)",
            company="AppWorks",
            department="Backend",
            level="Senior",
            min_exp=2,
            region="India",
            skills_raw=["python", "sql", "docker"],
            skills_norm=["Python", "SQL", "Docker"],
            posting_status="Fresh",
            apply_url="https://example.com/be-stretch",
            active=True,
        ),
        Job(
            title="General Software Trainee",
            company="NoTagsCo",
            department="Data Analytics",
            level="Junior/Fresher",
            min_exp=0,
            region="India",
            skills_raw=[],
            skills_norm=[],
            posting_status="Fresh",
            apply_url="https://example.com/no-skills",
            active=True,
        ),
        Job(
            title="Old Stale Role",
            company="OldCo",
            department="Data Analytics",
            level="Junior/Fresher",
            min_exp=0,
            region="India",
            skills_raw=["python", "sql"],
            skills_norm=["Python", "SQL"],
            posting_status="Stale",
            apply_url="https://example.com/stale",
            active=True,
        ),
    ]
    db_session.add_all(jobs)
    db_session.commit()

    extractor = SkillExtractor(get_settings().skill_kb_path)
    skills = ["Python", "SQL", "Pandas"]
    parsed_json = {
        "summary": "Final year student interested in data analytics and data science.",
        "projects": ["Built sales analytics dashboards with Python, SQL, and Pandas."],
        "raw_text": "Python SQL Pandas data analytics dashboard EDA",
    }
    top_fields = [f.model_dump() for f in infer_top_fields(skills, parsed_json, db_session, extractor)]
    assert top_fields
    assert top_fields[0]["department"] in {"Data Analytics", "Data Science"}

    all_jobs = db_session.query(Job).all()
    ranked, banner = rank_jobs(
        jobs=all_jobs,
        resume_text=parsed_json["raw_text"],
        resume_skills=skills,
        effective_level="fresher",
        top_fields=top_fields,
        preferred_region="India",
        extractor=extractor,
    )

    # Stale job excluded by default
    urls = [j["apply_url"] for j in ranked]
    assert "https://example.com/stale" not in urls

    # Top matches are junior data roles, well above Senior DevOps
    top_urls = urls[:2]
    assert "https://example.com/da-jr" in top_urls
    assert "https://example.com/ds-jr" in top_urls
    assert urls.index("https://example.com/devops-sr") > urls.index("https://example.com/da-jr")
    assert urls.index("https://example.com/devops-sr") > urls.index("https://example.com/ds-jr")

    # Stretch job properly labeled
    stretch_job = next(j for j in ranked if j["apply_url"] == "https://example.com/be-stretch")
    assert stretch_job["is_stretch"] is True
    assert "Stretch" in stretch_job["reason"]

    # No-skills job properly marked limited_data
    no_skills_job = next(j for j in ranked if j["apply_url"] == "https://example.com/no-skills")
    assert no_skills_job["limited_data"] is True

    # Fresher banner shown honestly
    assert banner["show"] is True
    assert "entry-level" in banner["message"]
