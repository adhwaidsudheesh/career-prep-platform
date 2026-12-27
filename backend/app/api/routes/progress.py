from __future__ import annotations

from collections import Counter
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import get_current_user
from app.db.database import get_db
from app.models.db_models import (
    Analysis,
    InterviewSession,
    OAProblem,
    OASubmission,
    Profile,
    RoadmapPlan,
    Shortlist,
    User,
)
from app.services.profile_service import build_profile_dict
from app.services.roadmap_service import compute_roadmap_progress_pct

router = APIRouter(prefix="/progress", tags=["progress"])


@router.get("/summary")
def progress_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    profile = db.query(Profile).filter(Profile.user_id == current_user.id).first()
    prof_dict = build_profile_dict(profile, settings)

    # Shortlist counts by status
    sl_rows = db.query(Shortlist.status).filter(Shortlist.user_id == current_user.id).all()
    status_counts = Counter(r[0] for r in sl_rows)
    shortlist_by_status = {
        s: status_counts.get(s, 0)
        for s in ("saved", "applied", "interviewing", "rejected", "offer")
    }

    # Analyses
    ana_rows = (
        db.query(Analysis)
        .filter(Analysis.user_id == current_user.id)
        .order_by(Analysis.created_at.desc())
        .all()
    )
    avg_analysis_score = (
        round(sum(a.score for a in ana_rows) / len(ana_rows), 1) if ana_rows else None
    )

    # Interview sessions + trend chart
    int_rows = (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id == current_user.id)
        .order_by(InterviewSession.created_at.asc())
        .all()
    )
    interview_trend = [
        {
            "id": r.id,
            "date": r.created_at.isoformat(),
            "score": round(r.overall_score, 1),
            "label": (r.jd_text or "").splitlines()[0][:40] if r.jd_text else f"Session #{r.id}",
        }
        for r in int_rows
        if r.overall_score is not None
    ]

    # OA problems solved by topic
    sub_rows = (
        db.query(OASubmission, OAProblem)
        .join(OAProblem, OASubmission.problem_id == OAProblem.id)
        .filter(OASubmission.user_id == current_user.id)
        .all()
    )
    solved_problem_ids: set[int] = set()
    topic_solved: Counter[str] = Counter()
    for sub, prob in sub_rows:
        if sub.total > 0 and sub.passed == sub.total and prob.id not in solved_problem_ids:
            solved_problem_ids.add(prob.id)
            for t in (prob.topics or []):
                topic_solved[t] += 1

    # Roadmap plans
    rm_rows = (
        db.query(RoadmapPlan)
        .filter(RoadmapPlan.user_id == current_user.id)
        .order_by(RoadmapPlan.created_at.desc())
        .all()
    )
    roadmaps = []
    for rm in rm_rows:
        done, total, pct = compute_roadmap_progress_pct(rm.plan_json or {}, rm.progress_json or {})
        roadmaps.append(
            {
                "id": rm.id,
                "kind": rm.kind,
                "department": rm.department,
                "days": rm.days,
                "title": (rm.plan_json or {}).get("target_title") or rm.department or "Roadmap",
                "done_items": done,
                "total_items": total,
                "progress_pct": pct,
                "created_at": rm.created_at.isoformat(),
            }
        )

    return {
        "profile": {
            "has_profile": prof_dict["has_profile"],
            "completeness": prof_dict["completeness"],
            "skills_count": len(prof_dict["skills"]),
            "effective_level": prof_dict["effective_level"],
            "college_years": prof_dict["college_years"],
            "internship_count": prof_dict["internship_count"],
            "top_fields": [f["department"] for f in prof_dict["fields"]],
        },
        "shortlist": {
            "total": sum(shortlist_by_status.values()),
            "by_status": shortlist_by_status,
        },
        "analyses": {
            "count": len(ana_rows),
            "average_score": avg_analysis_score,
            "recent": [
                {
                    "id": a.id,
                    "jd_title": a.jd_title,
                    "score": a.score,
                    "created_at": a.created_at.isoformat(),
                }
                for a in ana_rows[:5]
            ],
        },
        "interviews": {
            "total_sessions": len(int_rows),
            "completed_sessions": len(interview_trend),
            "trend": interview_trend,
        },
        "oa": {
            "total_submissions": len(sub_rows),
            "unique_solved": len(solved_problem_ids),
            "total_problems": db.query(OAProblem).count(),
            "solved_by_topic": [
                {"topic": k, "count": v} for k, v in topic_solved.most_common(12)
            ],
        },
        "roadmaps": roadmaps,
    }
