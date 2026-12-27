from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import get_current_user
from app.db.database import get_db
from app.models.db_models import Job, Profile, Shortlist, User
from app.models.schemas import (
    ImportSummaryResponse,
    JobItem,
    JobListResponse,
    JobMatchBanner,
    JobMatchesResponse,
    JobsFilterMeta,
    MatchedJobItem,
)
from app.services.job_importer import import_jobs_from_workbook
from app.services.job_matcher import job_to_dict, rank_jobs
from app.services.skill_extractor import SkillExtractor

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _filter_meta(db: Session) -> JobsFilterMeta:
    rows = db.query(Job.department, Job.level, Job.region, Job.work_mode).filter(Job.active.is_(True)).all()
    departments = sorted({r[0] for r in rows if r[0]})
    levels = sorted({r[1] for r in rows if r[1]})
    regions = sorted({r[2] for r in rows if r[2]})
    work_modes = sorted({r[3] for r in rows if r[3]})
    return JobsFilterMeta(
        departments=departments,
        levels=levels,
        regions=regions,
        work_modes=work_modes,
        total_active_jobs=len(rows),
    )


def _user_shortlist_map(db: Session, user_id: int) -> dict[int, tuple[int, str]]:
    rows = db.query(Shortlist.job_id, Shortlist.id, Shortlist.status).filter(Shortlist.user_id == user_id).all()
    return {r[0]: (r[1], r[2]) for r in rows}


@router.get("", response_model=JobListResponse)
def list_jobs(
    search: str | None = Query(default=None),
    department: str | None = Query(default=None),
    level: str | None = Query(default=None),
    region: str | None = Query(default=None),
    work_mode: str | None = Query(default=None),
    posted_within_days: int | None = Query(default=None, ge=1, le=365),
    include_stale: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobListResponse:
    q = db.query(Job).filter(Job.active.is_(True))
    if not include_stale:
        q = q.filter(Job.posting_status != "Stale")
    if department:
        q = q.filter(Job.department == department)
    if level:
        q = q.filter(Job.level == level)
    if region:
        q = q.filter(Job.region == region)
    if work_mode:
        q = q.filter(Job.work_mode == work_mode)
    if posted_within_days:
        cutoff = datetime.now(timezone.utc) - timedelta(days=posted_within_days)
        q = q.filter(Job.posted_on >= cutoff)
    jobs = q.order_by(Job.posted_on.desc().nullslast(), Job.id.desc()).all()
    if search:
        term = search.lower()
        jobs = [
            j for j in jobs
            if term in f"{j.title} {j.company} {j.department} {' '.join(j.skills_norm or [])} {' '.join(j.skills_raw or [])}".lower()
        ]
    total = len(jobs)
    start = (page - 1) * page_size
    page_jobs = jobs[start : start + page_size]
    sl_map = _user_shortlist_map(db, current_user.id)
    return JobListResponse(
        items=[JobItem(**job_to_dict(j, sl_map)) for j in page_jobs],
        total=total,
        page=page,
        page_size=page_size,
        meta=_filter_meta(db),
    )


@router.get("/matches", response_model=JobMatchesResponse)
def get_job_matches(
    search: str | None = Query(default=None),
    department: str | None = Query(default=None),
    level: str | None = Query(default=None),
    region: str | None = Query(default=None),
    work_mode: str | None = Query(default=None),
    posted_within_days: int | None = Query(default=None, ge=1, le=365),
    include_stale: bool = Query(default=False),
    sort_by: str = Query(default="match", pattern="^(match|date)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> JobMatchesResponse:
    profile = db.query(Profile).filter(Profile.user_id == current_user.id).first()
    effective_level = (profile.level_override or profile.level_guess) if profile else "fresher"
    preferred_region = profile.preferred_region if profile and profile.preferred_region else "India"
    resume_skills = list(profile.skills_json or []) if profile else []
    resume_text = str((profile.parsed_json or {}).get("raw_text") or "") if profile else ""
    top_fields = list(profile.fields_json or []) if profile else []

    jobs = db.query(Job).filter(Job.active.is_(True)).all()
    sl_map = _user_shortlist_map(db, current_user.id)
    extractor = SkillExtractor(settings.skill_kb_path)

    ranked, banner = rank_jobs(
        jobs=jobs,
        resume_text=resume_text,
        resume_skills=resume_skills,
        effective_level=effective_level,
        top_fields=top_fields,
        preferred_region=preferred_region,
        extractor=extractor,
        shortlist_map=sl_map,
        search=search,
        department=department,
        level=level,
        region=region,
        work_mode=work_mode,
        posted_within_days=posted_within_days,
        include_stale=include_stale,
        sort_by=sort_by,
    )
    total = len(ranked)
    start = (page - 1) * page_size
    page_items = [MatchedJobItem(**item) for item in ranked[start : start + page_size]]

    return JobMatchesResponse(
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        effective_level=effective_level,
        preferred_region=preferred_region,
        banner=JobMatchBanner(**banner),
        meta=_filter_meta(db),
    )


@router.get("/{job_id}", response_model=JobItem)
def get_job(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobItem:
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    sl_map = _user_shortlist_map(db, current_user.id)
    return JobItem(**job_to_dict(job, sl_map))


@router.post("/import", response_model=ImportSummaryResponse)
async def import_jobs_upload(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ImportSummaryResponse:
    admins = settings.admin_email_set
    # In production, ADMIN_EMAILS must explicitly contain the caller.
    # In local dev with no ADMIN_EMAILS set, allow the signed-in local user to import their workbook.
    if admins and current_user.email.lower() not in admins:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required to import jobs.")
    if not admins and settings.app_env.lower() == "production":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No admins configured for job import.")

    suffix = Path(file.filename or "").suffix.lower()
    if suffix != ".xlsx":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please upload an .xlsx job workbook.")

    content = await file.read()
    with NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)
    try:
        extractor = SkillExtractor(settings.skill_kb_path)
        summary = import_jobs_from_workbook(tmp_path, db, extractor)
    finally:
        tmp_path.unlink(missing_ok=True)
    return ImportSummaryResponse(**summary)
