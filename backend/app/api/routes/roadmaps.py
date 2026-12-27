from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import get_current_user
from app.db.database import get_db
from app.models.db_models import Job, Profile, RoadmapPlan, User
from app.models.schemas import (
    CareerRoadmapRequest,
    CountdownRoadmapRequest,
    RoadmapPlanDetail,
    RoadmapPlanSummary,
    RoadmapProgressUpdateRequest,
)
from app.services.jd_parser import build_synthetic_jd
from app.services.roadmap_service import (
    build_career_roadmap,
    build_countdown_plan,
    compute_roadmap_progress_pct,
    load_curated_roadmaps,
)

router = APIRouter(prefix="/roadmaps", tags=["roadmaps"])


def _to_summary(row: RoadmapPlan) -> RoadmapPlanSummary:
    done, total, pct = compute_roadmap_progress_pct(row.plan_json or {}, row.progress_json or {})
    return RoadmapPlanSummary(
        id=row.id,
        kind=row.kind,
        department=row.department,
        job_id=row.job_id,
        days=row.days,
        title=(row.plan_json or {}).get("target_title") or row.department or "Roadmap",
        done_items=done,
        total_items=total,
        progress_pct=pct,
        created_at=row.created_at,
    )


def _to_detail(row: RoadmapPlan) -> RoadmapPlanDetail:
    done, total, pct = compute_roadmap_progress_pct(row.plan_json or {}, row.progress_json or {})
    return RoadmapPlanDetail(
        id=row.id,
        kind=row.kind,
        department=row.department,
        job_id=row.job_id,
        days=row.days,
        plan=row.plan_json or {},
        progress=row.progress_json or {},
        done_items=done,
        total_items=total,
        progress_pct=pct,
        created_at=row.created_at,
    )


@router.get("/departments")
def list_departments(
    current_user: User = Depends(get_current_user),  # noqa: ARG001
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[dict]:
    curated = set(load_curated_roadmaps(settings).keys())
    rows = (
        db.query(Job.department, func.count(Job.id))
        .filter(Job.active.is_(True))
        .group_by(Job.department)
        .order_by(func.count(Job.id).desc())
        .all()
    )
    if rows:
        return [
            {"department": dept, "job_count": cnt, "curated": dept in curated}
            for dept, cnt in rows
        ]
    # Fallback when no workbook imported yet
    fallback_depts = [
        "Software Engineering", "DevOps", "Data Engineering", "Full Stack", "Security", "Backend",
        "QA & Testing", "Data Analytics", "AI Engineering", "Data Science", "ML & AI",
        "Frontend", "Mobile", "SRE", "Embedded", "Hardware", "Network Engineering",
    ]
    return [{"department": d, "job_count": 0, "curated": d in curated} for d in fallback_depts]


@router.get("/plans", response_model=list[RoadmapPlanSummary])
def list_plans(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RoadmapPlanSummary]:
    rows = (
        db.query(RoadmapPlan)
        .filter(RoadmapPlan.user_id == current_user.id)
        .order_by(RoadmapPlan.created_at.desc())
        .limit(50)
        .all()
    )
    return [_to_summary(r) for r in rows]


@router.post("/career", response_model=RoadmapPlanDetail, status_code=status.HTTP_201_CREATED)
def create_career_roadmap(
    payload: CareerRoadmapRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RoadmapPlanDetail:
    profile = db.query(Profile).filter(Profile.user_id == current_user.id).first()
    profile_skills = list(profile.skills_json or []) if profile else []

    dept = (payload.department or "").strip()
    if not dept:
        if profile and profile.fields_json:
            dept = str(profile.fields_json[0].get("department") or "Software Engineering")
        else:
            dept = "Software Engineering"

    plan_json = build_career_roadmap(
        department=dept,
        days=payload.days,
        profile_skills=profile_skills,
        db=db,
        settings=settings,
    )
    # Pre-tick skills the user already has? Keep ticks explicit so progress reflects study/completion!
    row = RoadmapPlan(
        user_id=current_user.id,
        kind="career",
        department=dept,
        job_id=None,
        days=int(plan_json["days"]),
        plan_json=plan_json,
        progress_json={},
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _to_detail(row)


@router.post("/countdown", response_model=RoadmapPlanDetail, status_code=status.HTTP_201_CREATED)
def create_countdown_roadmap(
    payload: CountdownRoadmapRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RoadmapPlanDetail:
    profile = db.query(Profile).filter(Profile.user_id == current_user.id).first()
    profile_skills = list(profile.skills_json or []) if profile else []

    job: Job | None = None
    jd_text = (payload.jd_text or "").strip()
    if payload.job_id is not None:
        job = db.query(Job).filter(Job.id == payload.job_id).first()
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected job not found.")
        if len(jd_text) < 20:
            jd_text = build_synthetic_jd(
                title=job.title,
                company=job.company,
                department=job.department,
                level=job.level,
                min_exp=job.min_exp,
                region=job.region,
                work_mode=job.work_mode,
                skills=job.skills_norm or job.skills_raw or [],
            )

    if len(jd_text) < 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Paste a job description or pick a shortlisted job to build a countdown plan.",
        )

    plan_json = build_countdown_plan(
        days=payload.days,
        jd_text=jd_text,
        job=job,
        profile_skills=profile_skills,
        db=db,
        settings=settings,
    )
    row = RoadmapPlan(
        user_id=current_user.id,
        kind="countdown",
        department=plan_json.get("department"),
        job_id=job.id if job else None,
        days=int(plan_json["days"]),
        plan_json=plan_json,
        progress_json={},
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _to_detail(row)


@router.get("/{plan_id}", response_model=RoadmapPlanDetail)
def get_plan(
    plan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoadmapPlanDetail:
    row = (
        db.query(RoadmapPlan)
        .filter(RoadmapPlan.id == plan_id, RoadmapPlan.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roadmap plan not found.")
    return _to_detail(row)


@router.patch("/{plan_id}/progress", response_model=RoadmapPlanDetail)
def update_plan_progress(
    plan_id: int,
    payload: RoadmapProgressUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoadmapPlanDetail:
    row = (
        db.query(RoadmapPlan)
        .filter(RoadmapPlan.id == plan_id, RoadmapPlan.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roadmap plan not found.")
    merged = dict(row.progress_json or {})
    for k, v in payload.progress.items():
        merged[str(k)] = bool(v)
    row.progress_json = merged
    db.commit()
    db.refresh(row)
    return _to_detail(row)
