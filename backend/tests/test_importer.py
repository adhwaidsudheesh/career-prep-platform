from __future__ import annotations

from pathlib import Path
import openpyxl

from app.core.config import get_settings
from app.models.db_models import Job
from app.services.job_importer import import_jobs_from_workbook
from app.services.skill_extractor import SkillExtractor


HEADERS = [
    "Level", "Job Title", "Company", "Department", "Seniority Tag", "Min Exp (Yrs)",
    "Employment Type", "Work Mode", "Location", "Region", "Visa Sponsorship", "Relocation",
    "Salary", "Company Type", "Company Size", "Key Skills", "Job Source", "Posting Status",
    "Posted On", "Apply",
]


def _write_workbook(path: Path, include_third_row: bool = True) -> None:
    wb = openpyxl.Workbook()
    # Summary sheet must be skipped
    summary = wb.active
    summary.title = "Summary"
    summary.append(["Sheet", "Jobs"])
    summary.append(["Data Engineering", 2])

    ws_de = wb.create_sheet("Data Engineering")
    ws_de.append(HEADERS)
    rows = [
        ("Junior/Fresher", "Junior Data Engineer", "DataCo", "Data Engineering", "Entry", 0, "Full-time", "Hybrid", "Bengaluru", "India", "", "", "", "", "", "python, sql, ci-cd, custom-tag-xyz", "LinkedIn", "Fresh", "2026-09-25", "Apply ->", "https://careers.example.com/de-1"),
        # Duplicate apply URL to verify dedupe
        ("Junior/Fresher", "Junior Data Engineer (dup)", "DataCo", "Data Engineering", "Entry", 0, "Full-time", "Hybrid", "Bengaluru", "India", "", "", "", "", "", "python, sql", "LinkedIn", "Fresh", "2026-09-25", "Apply ->", "https://careers.example.com/de-1"),
        # Job with no skills
        ("Senior", "Platform Engineer", "CloudInc", "Data Engineering", "Senior", 4, "Full-time", "Remote", "", "Global Remote", "", "", "", "", "", "", "Company Site", "Fresh", "2026-09-20", "Apply ->", "https://careers.example.com/de-2"),
    ]
    if include_third_row:
        rows.append(
            ("Senior", "DevOps Engineer", "OpsCorp", "DevOps", "Senior", 5, "", "Remote", "", "Global Remote", "", "", "", "", "", "k8s, terraform, postgres", "JobBoard", "Evergreen", "2026-09-10", "Apply ->", "https://careers.example.com/devops-1")
        )

    for r_idx, row in enumerate(rows, start=2):
        values, url = row[:-1], row[-1]
        ws_de.append(list(values))
        cell = ws_de.cell(row=r_idx, column=len(HEADERS))
        cell.hyperlink = url

    wb.save(path)


def test_importer_counts_dedupes_hyperlinks_and_deactivates(db_session, tmp_path):
    wb_path = tmp_path / "jobs.xlsx"
    _write_workbook(wb_path, include_third_row=True)

    extractor = SkillExtractor(get_settings().skill_kb_path)
    summary = import_jobs_from_workbook(wb_path, db_session, extractor)

    assert "Summary" not in summary["rows_per_sheet"]
    assert summary["total_rows"] == 4
    assert summary["unique_urls"] == 3
    assert summary["duplicates_skipped"] == 1
    assert summary["inserted"] == 3
    assert summary["updated"] == 0
    assert summary["deactivated"] == 0
    assert summary["no_skills_count"] == 1

    # Verify hyperlink extraction + alias normalization + unmapped tag kept
    job = db_session.query(Job).filter(Job.apply_url == "https://careers.example.com/de-1").first()
    assert job is not None
    assert "Python" in job.skills_norm
    assert "SQL" in job.skills_norm
    assert "CI/CD" in job.skills_norm
    assert "custom-tag-xyz" in job.skills_norm

    devops = db_session.query(Job).filter(Job.apply_url == "https://careers.example.com/devops-1").first()
    assert devops is not None
    assert "Kubernetes" in devops.skills_norm
    assert "Terraform" in devops.skills_norm
    assert "PostgreSQL" in devops.skills_norm

    # Re-import without devops-1 -> idempotent update + devops-1 marked inactive
    _write_workbook(wb_path, include_third_row=False)
    summary2 = import_jobs_from_workbook(wb_path, db_session, extractor)
    assert summary2["inserted"] == 0
    assert summary2["updated"] == 2
    assert summary2["deactivated"] == 1

    db_session.refresh(devops)
    assert devops.active is False
