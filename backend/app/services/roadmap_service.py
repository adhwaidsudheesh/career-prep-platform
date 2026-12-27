from __future__ import annotations

import json
import math
from collections import Counter
from typing import Any
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.db_models import Job, OAProblem
from app.services.code_runner import score_problem_relevance, seed_oa_problems
from app.services.skill_extractor import SkillExtractor


STAGE_ORDER = ["Foundations", "Core skills", "Projects", "Interview prep", "Advanced"]
ALLOWED_CAREER_DAYS = {30, 60, 90, 150, 365}


def load_curated_roadmaps(settings: Settings) -> dict[str, Any]:
    if settings.roadmaps_path.exists():
        return json.loads(settings.roadmaps_path.read_text(encoding="utf-8"))
    return {}


def get_department_market_stats(db: Session, department: str, top_n: int = 25) -> tuple[int, list[dict[str, Any]]]:
    """Compute real skill-tag frequencies from active workbook jobs for a department."""
    jobs = (
        db.query(Job.skills_norm)
        .filter(Job.active.is_(True), Job.department == department)
        .all()
    )
    total_jobs = len(jobs)
    if total_jobs == 0:
        return 0, []
    counts: Counter[str] = Counter()
    for (skills_norm,) in jobs:
        for s in set(skills_norm or []):
            if s:
                counts[s] += 1
    stats = [
        {
            "skill": skill,
            "count": count,
            "total_jobs": total_jobs,
            "pct": round((count / total_jobs) * 100, 1),
        }
        for skill, count in counts.most_common(top_n)
    ]
    return total_jobs, stats


def _order_by_prerequisites(skill_names: list[str], extractor: SkillExtractor) -> list[str]:
    """Simple prerequisite-first topological ordering (stable fallback for cycles/missing)."""
    lower_map = {s.lower(): s for s in skill_names}
    visited: set[str] = set()
    ordered: list[str] = []

    def visit(skill: str, visiting: set[str]) -> None:
        key = skill.lower()
        if key in visited or key in visiting:
            return
        visiting.add(key)
        item = extractor.by_name.get(key)
        if item:
            for prereq in item.get("prerequisites") or []:
                pk = prereq.lower()
                if pk in lower_map and pk not in visited:
                    visit(lower_map[pk], visiting)
        visiting.discard(key)
        visited.add(key)
        ordered.append(skill)

    for s in skill_names:
        visit(s, set())
    return ordered


def build_career_roadmap(
    *,
    department: str,
    days: int,
    profile_skills: list[str],
    db: Session,
    settings: Settings,
) -> dict[str, Any]:
    """Build a staged career roadmap backed by real workbook stats + curated roadmaps.json + skills KB."""
    target_days = days if days in ALLOWED_CAREER_DAYS else 90
    extractor = SkillExtractor(settings.skill_kb_path)
    curated_all = load_curated_roadmaps(settings)
    curated = curated_all.get(department)
    total_jobs, market_stats = get_department_market_stats(db, department, top_n=25)
    market_pct_map = {m["skill"].lower(): m["pct"] for m in market_stats}
    user_skill_set = {extractor.normalize_tag(s).lower() for s in profile_skills if s.strip()}

    stages_output: list[dict[str, Any]] = []
    flat_items: list[dict[str, Any]] = []

    if curated:
        source_mode = "curated + workbook market data"
        summary = curated.get("summary", "")
        raw_stages = curated.get("stages", {})
        for stage_name in STAGE_ORDER:
            st = raw_stages.get(stage_name)
            if not st:
                continue
            ordered_skills = _order_by_prerequisites(list(st.get("skills") or []), extractor)
            stage_items: list[dict[str, Any]] = []
            for sk in ordered_skills:
                item_id = f"skill:{stage_name.lower().replace(' ', '_')}:{sk.lower().replace(' ', '_')}"
                pct = market_pct_map.get(sk.lower())
                rec = extractor.recommendation_for(sk)
                kb = extractor.by_name.get(sk.lower()) or {}
                obj = {
                    "id": item_id,
                    "kind": "skill",
                    "stage": stage_name,
                    "title": sk,
                    "has_skill": sk.lower() in user_skill_set,
                    "pct_jobs": pct,
                    "recommendation": rec,
                    "interview_topics": list(kb.get("interview_topics") or [])[:4],
                }
                stage_items.append(obj)
                flat_items.append(obj)
            for p_idx, proj in enumerate(st.get("projects") or []):
                item_id = f"proj:{stage_name.lower().replace(' ', '_')}:{p_idx}"
                obj = {
                    "id": item_id,
                    "kind": "project",
                    "stage": stage_name,
                    "title": f"Build: {proj}",
                    "has_skill": False,
                    "pct_jobs": None,
                    "recommendation": "Put it on GitHub with a clear README, tests, and honest metrics.",
                    "interview_topics": [],
                }
                stage_items.append(obj)
                flat_items.append(obj)
            stages_output.append(
                {
                    "name": stage_name,
                    "focus": st.get("focus", ""),
                    "items": stage_items,
                    "docs": list(st.get("docs") or []),
                }
            )
    else:
        source_mode = "generated from workbook market data + skills KB"
        summary = f"Market-ordered learning roadmap for {department}, derived from active job openings and the skills knowledge base."
        # Use market top skills (fallback to KB skills tagged for this department)
        candidate_skills = [m["skill"] for m in market_stats[:18]]
        if not candidate_skills:
            candidate_skills = [
                s["name"] for s in extractor.skills
                if department.lower() in [d.lower() for d in (s.get("departments") or [])]
            ][:15]
        ordered = _order_by_prerequisites(candidate_skills, extractor)

        # Partition across 5 stages
        buckets: dict[str, list[str]] = {name: [] for name in STAGE_ORDER}
        for idx, sk in enumerate(ordered):
            if idx < 4:
                buckets["Foundations"].append(sk)
            elif idx < 9:
                buckets["Core skills"].append(sk)
            elif idx < 12:
                buckets["Projects"].append(sk)
            elif idx < 14:
                buckets["Interview prep"].append(sk)
            else:
                buckets["Advanced"].append(sk)
        if not buckets["Interview prep"]:
            buckets["Interview prep"].extend(["Communication", "Problem Solving"])

        focus_map = {
            "Foundations": f"Core prerequisites asked across {department} openings.",
            "Core skills": f"Most frequently requested technical skills in {department}.",
            "Projects": "Build portfolio evidence demonstrating these tools together.",
            "Interview prep": "Practice technical tradeoffs, mock interviews, and STAR stories.",
            "Advanced": "Higher-frequency specialization skills to stand out.",
        }
        for stage_name in STAGE_ORDER:
            sks = buckets[stage_name]
            if not sks:
                continue
            stage_items = []
            for sk in sks:
                kb = extractor.by_name.get(sk.lower()) or {}
                item_id = f"skill:{stage_name.lower().replace(' ', '_')}:{sk.lower().replace(' ', '_')}"
                obj = {
                    "id": item_id,
                    "kind": "skill",
                    "stage": stage_name,
                    "title": sk,
                    "has_skill": sk.lower() in user_skill_set,
                    "pct_jobs": market_pct_map.get(sk.lower()),
                    "recommendation": extractor.recommendation_for(sk),
                    "interview_topics": list(kb.get("interview_topics") or [])[:4],
                }
                stage_items.append(obj)
                flat_items.append(obj)
            if stage_name == "Projects" and sks:
                first_kb = extractor.by_name.get(sks[0].lower()) or {}
                proj_text = (first_kb.get("example_projects") or [f"Hands-on {department} portfolio project"])[0]
                proj_obj = {
                    "id": "proj:projects:0",
                    "kind": "project",
                    "stage": stage_name,
                    "title": f"Build: {proj_text}",
                    "has_skill": False,
                    "pct_jobs": None,
                    "recommendation": "Include tests, clear tradeoffs, and measured outcomes.",
                    "interview_topics": [],
                }
                stage_items.append(proj_obj)
                flat_items.append(proj_obj)
            stages_output.append(
                {
                    "name": stage_name,
                    "focus": focus_map[stage_name],
                    "items": stage_items,
                    "docs": [],
                }
            )

    # Spread items across duration (30 / 60 / 90 / 150 / 365 days) into weekly/milestone schedule
    total_weeks = max(1, math.ceil(target_days / 7))
    per_item_span = target_days / max(1, len(flat_items))
    schedule: list[dict[str, Any]] = []
    for idx, item in enumerate(flat_items):
        start_day = int(idx * per_item_span) + 1
        end_day = min(target_days, max(start_day, int((idx + 1) * per_item_span)))
        week_num = min(total_weeks, max(1, math.ceil(start_day / 7)))
        item["day_range"] = f"Day {start_day}–{end_day}" if end_day > start_day else f"Day {start_day}"
        item["week"] = week_num
        schedule.append({"id": item["id"], "week": week_num, "day_range": item["day_range"], "title": item["title"], "stage": item["stage"]})

    return {
        "kind": "career",
        "department": department,
        "days": target_days,
        "total_weeks": total_weeks,
        "source_mode": source_mode,
        "summary": summary,
        "total_department_jobs": total_jobs,
        "market_skills": [
            {
                **m,
                "has_skill": m["skill"].lower() in user_skill_set,
                "label": f"asked in {m['pct']:.0f}% of {department} jobs",
            }
            for m in market_stats
        ],
        "stages": stages_output,
        "total_items": len(flat_items),
        "known_skills_count": sum(1 for i in flat_items if i["kind"] == "skill" and i["has_skill"]),
    }


def build_countdown_plan(
    *,
    days: int,
    jd_text: str,
    job: Job | None,
    profile_skills: list[str],
    db: Session,
    settings: Settings,
) -> dict[str, Any]:
    """Build a day-by-day Interview Countdown plan (1-60 days) linking real OA problems & mocks."""
    num_days = max(1, min(60, int(days)))
    extractor = SkillExtractor(settings.skill_kb_path)
    user_skill_set = {extractor.normalize_tag(s).lower() for s in profile_skills if s.strip()}

    # Rank JD/job skills by department frequency + presence in target JD * not on resume
    jd_skills = [s["name"] for s in extractor.extract(jd_text)]
    if job and job.skills_norm:
        seen = {s.lower() for s in jd_skills}
        for s in job.skills_norm:
            if s.lower() not in seen:
                jd_skills.append(s)
                seen.add(s.lower())

    dept = job.department if job else "Software Engineering"
    _, market_stats = get_department_market_stats(db, dept, top_n=25)
    freq_map = {m["skill"].lower(): m["pct"] for m in market_stats}

    gap_skills: list[dict[str, Any]] = []
    for sk in jd_skills:
        sl = sk.lower()
        missing = sl not in user_skill_set
        weight = (freq_map.get(sl, 15.0) + 25.0) * (1.0 if missing else 0.2)
        gap_skills.append(
            {
                "skill": sk,
                "missing": missing,
                "dept_pct": freq_map.get(sl),
                "priority_score": round(weight, 1),
                "recommendation": extractor.recommendation_for(sk),
            }
        )
    gap_skills.sort(key=lambda x: x["priority_score"], reverse=True)
    if not gap_skills:
        gap_skills = [
            {"skill": "Core Fundamentals", "missing": True, "dept_pct": None, "priority_score": 50.0, "recommendation": "Review your primary language, data structures, and past projects."}
        ]

    # Pick real OA problems relevant to JD
    problems = db.query(OAProblem).all()
    if not problems:
        seed_oa_problems(db, settings.oa_problems_path)
        problems = db.query(OAProblem).all()
    rel_problems = sorted(
        [(score_problem_relevance(p, [s["skill"] for s in gap_skills] + [jd_text[:1000]])[0], p) for p in problems],
        key=lambda pair: pair[0],
        reverse=True,
    )
    oa_pool = [p for _, p in rel_problems]

    # Allocation rules from spec 7.4(b)
    if num_days <= 3:
        focus_skills = [g["skill"] for g in gap_skills[:3]]
        strategy = "Sprint mode (1–3 days): top 3 gap skills, 1 mock interview, and light revision."
    elif num_days <= 14:
        focus_skills = [g["skill"] for g in gap_skills[: min(8, len(gap_skills))]]
        strategy = "Focused prep (4–14 days): gap skills, OA coding/SQL practice, 2–3 mock interviews, and final revision."
    else:
        focus_skills = [g["skill"] for g in gap_skills[: min(12, len(gap_skills))]]
        strategy = "Deep prep (15+ days): skill gaps, OA drills, a targeted mini-project, regular mock interviews, and rest day."

    day_plans: list[dict[str, Any]] = []
    mock_days: set[int] = set()
    if num_days == 1:
        mock_days = {1}
    elif num_days <= 3:
        mock_days = {max(1, num_days - 1)}
    elif num_days <= 14:
        mock_days = {max(2, num_days // 3), max(3, (2 * num_days) // 3), num_days - 1}
        mock_days = {d for d in mock_days if 1 <= d < num_days}
    else:
        for d in range(5, num_days, 6):
            mock_days.add(d)
        mock_days.add(num_days - 1)

    for day in range(1, num_days + 1):
        is_final = (day == num_days and num_days >= 2)
        item_id = f"day:{day}"
        tasks: list[dict[str, Any]] = []
        topics: list[str] = []

        if is_final:
            title = "Light revision & rest"
            topics = ["Skim your notes & resume bullet metrics", "Prepare 2 questions for the interviewer"]
            tasks = [
                {"label": "Review your saved Resume Lab gap report", "to": "/resume"},
                {"label": "Stop studying early and rest well before the interview", "to": None},
            ]
        else:
            sk = focus_skills[(day - 1) % len(focus_skills)]
            kb = extractor.by_name.get(sk.lower()) or {}
            topics.append(sk)
            for t in (kb.get("interview_topics") or [])[:2]:
                topics.append(t)

            if num_days >= 15 and day >= num_days // 2 and day % 5 == 0:
                title = f"Mini-project milestone: {sk}"
                proj_hint = (kb.get("example_projects") or [f"Build a focused {sk} script with tests"])[0]
                tasks.append({"label": f"Work on project: {proj_hint}", "to": None})
            else:
                title = f"Focus: {sk}"
                tasks.append({"label": extractor.recommendation_for(sk), "to": None})

            if oa_pool and (num_days >= 4 or day == 1):
                prob = oa_pool[(day - 1) % len(oa_pool)]
                tasks.append({"label": f"Solve OA problem: {prob.title} ({prob.difficulty})", "to": "/interview"})

            if day in mock_days:
                tasks.append({"label": "Complete a 10-question Mock Interview session", "to": "/interview"})

        day_plans.append(
            {
                "id": item_id,
                "day": day,
                "title": title,
                "is_final_day": is_final,
                "topics": topics,
                "tasks": tasks,
            }
        )

    return {
        "kind": "countdown",
        "department": dept,
        "days": num_days,
        "strategy": strategy,
        "target_title": f"{job.title} — {job.company}" if job else (jd_text.splitlines()[0][:100] if jd_text else "Target role"),
        "ranked_gaps": gap_skills[:10],
        "mock_count": len(mock_days),
        "days_plan": day_plans,
        "total_items": len(day_plans),
    }


def compute_roadmap_progress_pct(plan_json: dict[str, Any], progress_json: dict[str, Any]) -> tuple[int, int, int]:
    total = int(plan_json.get("total_items") or 0)
    if total == 0:
        return 0, 0, 0
    done = sum(1 for v in (progress_json or {}).values() if v)
    return min(done, total), total, min(100, round((min(done, total) / total) * 100))
