from __future__ import annotations

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import get_current_user
from app.db.database import get_db
from app.models.db_models import InterviewSession, Job, Profile, User
from app.models.schemas import (
    InterviewAnswerRequest,
    InterviewSessionDetail,
    InterviewSessionSummary,
    InterviewStartRequest,
)
from app.services.answer_scorer import build_final_report, score_answer
from app.services.gap_analyzer import GapAnalyzer
from app.services.jd_parser import build_synthetic_jd

router = APIRouter(prefix="/interview", tags=["interview"])


def _to_detail(row: InterviewSession) -> InterviewSessionDetail:
    return InterviewSessionDetail(
        id=row.id,
        job_id=row.job_id,
        jd_text=row.jd_text,
        mode=row.mode,
        questions=list(row.questions_json or []),
        answers=list(row.answers_json or []),
        report=row.report_json,
        overall_score=row.overall_score,
        created_at=row.created_at,
    )


@router.post("/start", response_model=InterviewSessionDetail, status_code=status.HTTP_201_CREATED)
async def start_interview(
    payload: InterviewStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> InterviewSessionDetail:
    # Resolve resume text
    resume_text = (payload.resume_text or "").strip()
    if not resume_text:
        profile = db.query(Profile).filter(Profile.user_id == current_user.id).first()
        if profile and profile.parsed_json:
            resume_text = str(profile.parsed_json.get("raw_text") or "").strip()
            if not resume_text and profile.skills_json:
                resume_text = "Skills: " + ", ".join(profile.skills_json)
    if len(resume_text) < 20:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please upload your resume in Resume Lab first or paste resume text.",
        )

    # Resolve JD text (prefer pasted JD; fallback to selected job synthetic JD)
    jd_text = (payload.jd_text or "").strip()
    linked_job_id: int | None = None
    if payload.job_id is not None:
        job = db.query(Job).filter(Job.id == payload.job_id).first()
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected job not found.")
        linked_job_id = job.id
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
            detail="Please paste a job description (20+ chars) or pick a shortlisted job.",
        )

    analyzer = GapAnalyzer(settings)
    analysis = await analyzer.analyze(resume_text, jd_text)
    questions = [q.model_dump() for q in analysis.interview_questions[:10]]

    row = InterviewSession(
        user_id=current_user.id,
        job_id=linked_job_id,
        jd_text=jd_text[: settings.max_text_chars],
        mode=payload.mode,
        questions_json=questions,
        answers_json=[],
        report_json=None,
        overall_score=None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _to_detail(row)


@router.post("/{session_id}/answer")
def submit_answer(
    session_id: int,
    payload: InterviewAnswerRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    row = (
        db.query(InterviewSession)
        .filter(InterviewSession.id == session_id, InterviewSession.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")

    questions = list(row.questions_json or [])
    if payload.question_index < 0 or payload.question_index >= len(questions):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid question index.")

    evaluation = score_answer(
        question=questions[payload.question_index],
        transcript=payload.transcript,
        duration_seconds=payload.duration_seconds,
        input_mode=payload.input_mode,
    )

    answers = [a for a in list(row.answers_json or []) if a.get("question_index") != payload.question_index]
    answer_record = {
        "question_index": payload.question_index,
        "transcript": payload.transcript.strip(),
        "duration_seconds": payload.duration_seconds,
        "input_mode": payload.input_mode,
        "submitted_at": datetime.now(timezone.utc).isoformat(),
        "evaluation": evaluation,
    }
    answers.append(answer_record)
    answers.sort(key=lambda a: a["question_index"])

    row.answers_json = answers
    db.commit()
    db.refresh(row)
    return answer_record


@router.post("/{session_id}/finish", response_model=InterviewSessionDetail)
def finish_interview(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewSessionDetail:
    row = (
        db.query(InterviewSession)
        .filter(InterviewSession.id == session_id, InterviewSession.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")

    report = build_final_report(list(row.questions_json or []), list(row.answers_json or []))
    row.report_json = report
    row.overall_score = float(report["overall_score"])
    db.commit()
    db.refresh(row)
    return _to_detail(row)


@router.get("/sessions", response_model=list[InterviewSessionSummary])
def list_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[InterviewSessionSummary]:
    rows = (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id == current_user.id)
        .order_by(InterviewSession.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        InterviewSessionSummary(
            id=r.id,
            job_id=r.job_id,
            mode=r.mode,
            question_count=len(r.questions_json or []),
            answered_count=len(r.answers_json or []),
            overall_score=r.overall_score,
            jd_preview=(r.jd_text or "").splitlines()[0][:120] if r.jd_text else "Mock Interview",
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/{session_id}", response_model=InterviewSessionDetail)
def get_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewSessionDetail:
    row = (
        db.query(InterviewSession)
        .filter(InterviewSession.id == session_id, InterviewSession.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")
    return _to_detail(row)
