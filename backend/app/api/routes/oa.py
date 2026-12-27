from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import get_current_user
from app.db.database import get_db
from app.models.db_models import Job, OAProblem, OASubmission, User
from app.models.schemas import (
    OACodeRequest,
    OAProblemDetail,
    OAProblemSummary,
    OASubmissionSummary,
)
from app.services.code_runner import (
    evaluate_problem_tests,
    score_problem_relevance,
    seed_oa_problems,
)
from app.services.skill_extractor import SkillExtractor

router = APIRouter(prefix="/oa", tags=["oa"])


def _ensure_seeded(db: Session, settings: Settings) -> list[OAProblem]:
    problems = db.query(OAProblem).order_by(OAProblem.id.asc()).all()
    if not problems:
        seed_oa_problems(db, settings.oa_problems_path)
        problems = db.query(OAProblem).order_by(OAProblem.id.asc()).all()
    return problems


def _extract_jd_terms(jd_text: str | None, job_id: int | None, db: Session, settings: Settings) -> list[str]:
    terms: list[str] = []
    if job_id is not None:
        job = db.query(Job).filter(Job.id == job_id).first()
        if job:
            terms.extend(job.skills_norm or [])
            terms.extend(job.skills_raw or [])
            terms.append(job.department or "")
            terms.append(job.title or "")
    if jd_text and jd_text.strip():
        ex = SkillExtractor(settings.skill_kb_path)
        terms.extend([s["name"] for s in ex.extract(jd_text)])
        terms.append(jd_text[:1500])
    return terms


def _require_runner_enabled(settings: Settings) -> None:
    if not settings.enable_code_runner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Code runner is disabled on this server for safety (ENABLE_CODE_RUNNER=false). "
                "Enable ENABLE_CODE_RUNNER=true in .env only on a trusted local laptop."
            ),
        )


@router.get("/problems", response_model=list[OAProblemSummary])
def list_problems(
    jd_text: str | None = Query(default=None),
    job_id: int | None = Query(default=None),
    topic: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    language: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[OAProblemSummary]:
    problems = _ensure_seeded(db, settings)
    jd_terms = _extract_jd_terms(jd_text, job_id, db, settings)

    # Which problems has the current user already fully solved?
    solved_ids = {
        row[0]
        for row in db.query(OASubmission.problem_id)
        .filter(
            OASubmission.user_id == current_user.id,
            OASubmission.total > 0,
            OASubmission.passed == OASubmission.total,
        )
        .all()
    }

    scored: list[tuple[int, OAProblemSummary]] = []
    for p in problems:
        lang = str((p.tests_json or {}).get("language") or "python")
        if language and lang.lower() != language.lower():
            continue
        if difficulty and p.difficulty.lower() != difficulty.lower():
            continue
        if topic and topic.lower() not in [t.lower() for t in (p.topics or [])]:
            continue
        rel_score, matched = score_problem_relevance(p, jd_terms)
        scored.append(
            (
                rel_score,
                OAProblemSummary(
                    id=p.id,
                    slug=p.slug,
                    title=p.title,
                    difficulty=p.difficulty,
                    language=lang,
                    topics=list(p.topics or []),
                    company_tag=p.company_tag,
                    recommended=rel_score > 0,
                    matched_topics=matched,
                    solved=p.id in solved_ids,
                ),
            )
        )
    if jd_terms:
        scored.sort(key=lambda pair: (pair[0], pair[1].difficulty == "easy"), reverse=True)
    return [item for _, item in scored]


@router.get("/problems/{slug}", response_model=OAProblemDetail)
def get_problem(
    slug: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> OAProblemDetail:
    _ensure_seeded(db, settings)
    p = db.query(OAProblem).filter(OAProblem.slug == slug).first()
    if not p:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found.")

    tests_meta = p.tests_json or {}
    lang = str(tests_meta.get("language") or "python")
    subs = (
        db.query(OASubmission)
        .filter(OASubmission.user_id == current_user.id, OASubmission.problem_id == p.id)
        .order_by(OASubmission.created_at.desc())
        .limit(10)
        .all()
    )
    solved = any(s.total > 0 and s.passed == s.total for s in subs)

    return OAProblemDetail(
        id=p.id,
        slug=p.slug,
        title=p.title,
        difficulty=p.difficulty,
        language=lang,
        topics=list(p.topics or []),
        company_tag=p.company_tag,
        statement=p.statement,
        constraints=str(tests_meta.get("constraints") or ""),
        examples=list(tests_meta.get("examples") or []),
        starter_code=p.starter_code,
        sample_count=len(tests_meta.get("sample") or []),
        hidden_count=len(tests_meta.get("hidden") or []),
        solved=solved,
        recent_submissions=[
            {
                "id": s.id,
                "passed": s.passed,
                "total": s.total,
                "runtime_ms": s.runtime_ms,
                "created_at": s.created_at.isoformat(),
            }
            for s in subs
        ],
    )


@router.post("/run")
def run_code(
    payload: OACodeRequest,
    current_user: User = Depends(get_current_user),  # noqa: ARG001
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    _require_runner_enabled(settings)
    _ensure_seeded(db, settings)
    p = db.query(OAProblem).filter(OAProblem.slug == payload.slug).first()
    if not p:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found.")
    lang = str((p.tests_json or {}).get("language") or "python")
    return evaluate_problem_tests(
        language=lang,
        code=payload.code,
        tests_json=p.tests_json or {},
        include_hidden=False,
        timeout=float(settings.code_runner_timeout_seconds),
    )


@router.post("/submit")
def submit_code(
    payload: OACodeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    _require_runner_enabled(settings)
    _ensure_seeded(db, settings)
    p = db.query(OAProblem).filter(OAProblem.slug == payload.slug).first()
    if not p:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found.")
    lang = str((p.tests_json or {}).get("language") or "python")
    result = evaluate_problem_tests(
        language=lang,
        code=payload.code,
        tests_json=p.tests_json or {},
        include_hidden=True,
        timeout=float(settings.code_runner_timeout_seconds),
    )
    sub = OASubmission(
        user_id=current_user.id,
        problem_id=p.id,
        code=payload.code,
        passed=result["passed"],
        total=result["total"],
        runtime_ms=result["runtime_ms"],
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    result["submission_id"] = sub.id
    return result


@router.get("/submissions", response_model=list[OASubmissionSummary])
def list_submissions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OASubmissionSummary]:
    rows = (
        db.query(OASubmission, OAProblem)
        .join(OAProblem, OASubmission.problem_id == OAProblem.id)
        .filter(OASubmission.user_id == current_user.id)
        .order_by(OASubmission.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        OASubmissionSummary(
            id=sub.id,
            problem_slug=prob.slug,
            problem_title=prob.title,
            difficulty=prob.difficulty,
            topics=list(prob.topics or []),
            passed=sub.passed,
            total=sub.total,
            runtime_ms=sub.runtime_ms,
            created_at=sub.created_at,
        )
        for sub, prob in rows
    ]
