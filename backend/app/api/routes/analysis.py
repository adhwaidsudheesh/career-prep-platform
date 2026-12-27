from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import get_current_user
from app.db.database import get_db
from app.models.db_models import Analysis, Job, Profile, User
from app.models.schemas import AnalysisResponse, AnalysisSummary, AnalyzeRequest
from app.services.document_loader import DocumentParsingError, extract_upload_text
from app.services.gap_analyzer import GapAnalyzer
from app.services.jd_parser import build_synthetic_jd

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.post("", response_model=AnalysisResponse)
async def analyze(
    request: AnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AnalysisResponse:
    # Resume text: explicit or from user's saved profile
    resume_text = (request.resume_text or "").strip()
    if not resume_text:
        profile = db.query(Profile).filter(Profile.user_id == current_user.id).first()
        if profile and profile.parsed_json:
            resume_text = str(profile.parsed_json.get("raw_text") or "").strip()
            if not resume_text and profile.skills_json:
                resume_text = "Skills: " + ", ".join(profile.skills_json)
    if len(resume_text) < 20:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please upload your resume profile first or paste resume text (at least 20 characters).",
        )

    # JD text: prefer pasted text; fallback to synthetic JD built from selected job_id
    jd_text = (request.jd_text or "").strip()
    jd_title: str | None = None
    linked_job_id: int | None = None
    if request.job_id is not None:
        job = db.query(Job).filter(Job.id == request.job_id).first()
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected job not found.")
        linked_job_id = job.id
        jd_title = f"{job.title} — {job.company}"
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

    if len(jd_text) < 20:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please paste a job description (at least 20 characters) or pick a job from the Job Board.",
        )

    analyzer = GapAnalyzer(settings)
    result = await analyzer.analyze(resume_text, jd_text)
    if jd_title:
        result.jd_title = jd_title
    result.job_id = linked_job_id

    row = Analysis(
        user_id=current_user.id,
        job_id=linked_job_id,
        jd_text=jd_text[: settings.max_text_chars],
        jd_title=(result.jd_title or "Job Analysis")[:255],
        result_json=result.model_dump(mode="json"),
        score=result.overall_score,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    result.db_id = row.id
    result.created_at = row.created_at
    return result


@router.post("/upload-jd")
async def upload_jd_file(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),  # noqa: ARG001
    settings: Settings = Depends(get_settings),
) -> dict:
    try:
        text = await extract_upload_text(file, settings.max_upload_bytes)
    except DocumentParsingError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"filename": file.filename, "text": text[: settings.max_text_chars]}


@router.get("", response_model=list[AnalysisSummary])
def list_analyses(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AnalysisSummary]:
    rows = (
        db.query(Analysis)
        .filter(Analysis.user_id == current_user.id)
        .order_by(Analysis.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        AnalysisSummary(
            id=row.id,
            job_id=row.job_id,
            jd_title=row.jd_title,
            score=row.score,
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.get("/{analysis_db_id}", response_model=AnalysisResponse)
def get_analysis(
    analysis_db_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalysisResponse:
    row = (
        db.query(Analysis)
        .filter(Analysis.id == analysis_db_id, Analysis.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found.")
    data = dict(row.result_json or {})
    data["db_id"] = row.id
    data["created_at"] = row.created_at
    data["job_id"] = row.job_id
    data["jd_title"] = row.jd_title or data.get("jd_title")
    return AnalysisResponse(**data)
