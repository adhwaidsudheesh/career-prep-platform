"""CLI importer for the job openings Excel workbook.

Usage (PowerShell from backend/):
    python scripts\import_jobs.py data\jobs_seed.xlsx
"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.db.database import SessionLocal, init_db
from app.services.job_importer import import_jobs_from_workbook
from app.services.skill_extractor import SkillExtractor


def main() -> int:
    if len(sys.argv) < 2:
        default_path = BACKEND_DIR / "data" / "jobs_seed.xlsx"
        workbook_path = default_path
    else:
        workbook_path = Path(sys.argv[1])
        if not workbook_path.is_absolute():
            workbook_path = (Path.cwd() / workbook_path).resolve()

    if not workbook_path.exists():
        print(f"ERROR: Workbook not found at {workbook_path}")
        print("Place Job_Openings_Subscriber_Workbook_2026-09-29.xlsx at backend/data/jobs_seed.xlsx or pass its path.")
        return 1

    init_db()
    settings = get_settings()
    extractor = SkillExtractor(settings.skill_kb_path)
    db = SessionLocal()
    try:
        summary = import_jobs_from_workbook(workbook_path, db, extractor)
    finally:
        db.close()

    print("\n=== Job Import Summary ===")
    print("Rows per sheet:")
    for sheet, count in summary["rows_per_sheet"].items():
        print(f"  - {sheet}: {count}")
    print(f"Total rows read:      {summary['total_rows']}")
    print(f"Unique Apply URLs:    {summary['unique_urls']}")
    print(f"Duplicates skipped:   {summary['duplicates_skipped']}")
    print(f"Jobs inserted:        {summary['inserted']}")
    print(f"Jobs updated:         {summary['updated']}")
    print(f"Jobs deactivated:     {summary['deactivated']}")
    print(f"Jobs with no skills:  {summary['no_skills_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
