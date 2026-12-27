from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import openpyxl
from sqlalchemy.orm import Session

from app.models.db_models import Job
from app.services.skill_extractor import SkillExtractor


HEADER_ALIASES = {
    "level": "level",
    "job title": "title",
    "company": "company",
    "department": "department",
    "seniority tag": "seniority_tag",
    "min exp (yrs)": "min_exp",
    "employment type": "employment_type",
    "work mode": "work_mode",
    "location": "location",
    "region": "region",
    "visa sponsorship": "visa_sponsorship",
    "relocation": "relocation",
    "salary": "salary",
    "company type": "company_type",
    "company size": "company_size",
    "key skills": "key_skills",
    "job source": "source",
    "posting status": "posting_status",
    "posted on": "posted_on",
    "apply": "apply_url",
}


def _clean_str(value: Any) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    return s if s else None


def _parse_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace("+", "")
    try:
        return float(s)
    except ValueError:
        return None


def _parse_datetime(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    raw = str(value).strip()
    if not raw:
        return None
    for fmt in (
        "%Y-%m-%d",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%m/%d/%Y",
        "%d %b %Y",
        "%b %d, %Y",
    ):
        try:
            return datetime.strptime(raw[:19], fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _split_skills(value: Any) -> list[str]:
    if value is None:
        return []
    raw = str(value).strip()
    if not raw:
        return []
    return [part.strip() for part in raw.split(",") if part.strip()]


def import_jobs_from_workbook(
    workbook_path: Path,
    db: Session,
    extractor: SkillExtractor,
) -> dict[str, Any]:
    """Read all department sheets (except Summary), preserve hyperlinks, dedupe & upsert by apply_url.

    Must NOT use read_only=True because openpyxl drops cell hyperlinks in read-only mode.
    """
    if not workbook_path.exists():
        raise FileNotFoundError(f"Workbook not found: {workbook_path}")

    wb = openpyxl.load_workbook(workbook_path, data_only=True, read_only=False)
    try:
        rows_per_sheet: dict[str, int] = {}
        seen_urls: dict[str, dict[str, Any]] = {}
        total_rows = 0
        duplicates_skipped = 0

        for sheet_name in wb.sheetnames:
            if sheet_name.strip().lower() == "summary":
                continue
            ws = wb[sheet_name]
            header_row = [ws.cell(row=1, column=col).value for col in range(1, ws.max_column + 1)]
            col_map: dict[str, int] = {}
            for idx, header_val in enumerate(header_row, start=1):
                if header_val is None:
                    continue
                key = HEADER_ALIASES.get(str(header_val).strip().lower())
                if key:
                    col_map[key] = idx

            if "title" not in col_map or "apply_url" not in col_map:
                continue

            sheet_count = 0
            for row_idx in range(2, ws.max_row + 1):
                title = _clean_str(ws.cell(row=row_idx, column=col_map["title"]).value)
                if not title:
                    continue

                apply_cell = ws.cell(row=row_idx, column=col_map["apply_url"])
                apply_url = None
                if apply_cell.hyperlink and apply_cell.hyperlink.target:
                    apply_url = str(apply_cell.hyperlink.target).strip()
                elif apply_cell.value and str(apply_cell.value).strip().lower().startswith(("http://", "https://")):
                    apply_url = str(apply_cell.value).strip()

                if not apply_url:
                    continue

                def val(field: str):
                    col_idx = col_map.get(field)
                    return ws.cell(row=row_idx, column=col_idx).value if col_idx else None

                skills_raw = _split_skills(val("key_skills"))
                skills_norm = extractor.normalize_tags(skills_raw)
                department = _clean_str(val("department")) or sheet_name.strip()
                company = _clean_str(val("company")) or "Unknown"
                level = _clean_str(val("level")) or "Unspecified"
                posting_status = _clean_str(val("posting_status")) or "Fresh"

                record = {
                    "title": title[:300],
                    "company": company[:255],
                    "department": department[:120],
                    "level": level[:64],
                    "seniority_tag": _clean_str(val("seniority_tag")),
                    "min_exp": _parse_float(val("min_exp")),
                    "employment_type": _clean_str(val("employment_type")),
                    "work_mode": _clean_str(val("work_mode")),
                    "location": _clean_str(val("location")),
                    "region": _clean_str(val("region")),
                    "visa_sponsorship": _clean_str(val("visa_sponsorship")),
                    "relocation": _clean_str(val("relocation")),
                    "salary": _clean_str(val("salary")),
                    "company_type": _clean_str(val("company_type")),
                    "company_size": _clean_str(val("company_size")),
                    "skills_raw": skills_raw,
                    "skills_norm": skills_norm,
                    "source": _clean_str(val("source")),
                    "posting_status": posting_status[:64],
                    "posted_on": _parse_datetime(val("posted_on")),
                    "apply_url": apply_url[:1024],
                    "active": True,
                }

                sheet_count += 1
                total_rows += 1
                if apply_url in seen_urls:
                    duplicates_skipped += 1
                else:
                    seen_urls[apply_url] = record

            rows_per_sheet[sheet_name] = sheet_count
    finally:
        wb.close()

    # Load existing jobs keyed by apply_url
    existing_jobs = {job.apply_url: job for job in db.query(Job).all()}
    inserted = 0
    updated = 0
    no_skills_count = 0

    for url, data in seen_urls.items():
        if not data["skills_raw"]:
            no_skills_count += 1
        if url in existing_jobs:
            job = existing_jobs[url]
            for field, value in data.items():
                setattr(job, field, value)
            updated += 1
        else:
            db.add(Job(**data))
            inserted += 1

    # Mark jobs missing from the new file as inactive
    deactivated = 0
    for url, job in existing_jobs.items():
        if url not in seen_urls and job.active:
            job.active = False
            deactivated += 1

    db.commit()

    return {
        "rows_per_sheet": rows_per_sheet,
        "total_rows": total_rows,
        "unique_urls": len(seen_urls),
        "inserted": inserted,
        "updated": updated,
        "deactivated": deactivated,
        "no_skills_count": no_skills_count,
        "duplicates_skipped": duplicates_skipped,
    }
