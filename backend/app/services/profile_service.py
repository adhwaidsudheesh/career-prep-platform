from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.db_models import Job
from app.models.schemas import FieldInference, ParsedResume
from app.services.resume_parser import ResumeParser
from app.services.skill_extractor import SkillExtractor


DEPARTMENT_KEYWORDS: dict[str, list[str]] = {
    "Software Engineering": ["software", "engineer", "developer", "backend", "distributed", "oop", "algorithms"],
    "DevOps": ["devops", "ci/cd", "pipeline", "terraform", "kubernetes", "docker", "helm", "jenkins", "ansible"],
    "Data Engineering": ["data engineer", "etl", "elt", "pipeline", "spark", "airflow", "dbt", "warehouse", "kafka"],
    "Full Stack": ["full stack", "fullstack", "react", "node", "frontend", "backend", "end-to-end web"],
    "Security": ["security", "owasp", "siem", "pentest", "vulnerability", "iam", "cybersecurity", "soc"],
    "Backend": ["backend", "api", "rest", "graphql", "microservice", "database", "postgres", "fastapi", "django", "spring"],
    "QA & Testing": ["qa", "quality assurance", "test automation", "selenium", "playwright", "cypress", "jmeter", "testing"],
    "Data Analytics": ["analytics", "analyst", "dashboard", "tableau", "power bi", "kpi", "excel", "bi", "reporting"],
    "AI Engineering": ["ai engineer", "llm", "rag", "agent", "prompt", "embeddings", "vector", "generative ai", "genai"],
    "Data Science": ["data science", "data scientist", "statistics", "hypothesis", "a/b test", "eda", "pandas", "regression"],
    "ML & AI": ["machine learning", "deep learning", "pytorch", "tensorflow", "mlops", "computer vision", "model training"],
    "Frontend": ["frontend", "ui", "css", "react", "angular", "vue", "typescript", "accessibility", "tailwind"],
    "Mobile": ["mobile", "android", "ios", "flutter", "react native", "kotlin", "swift"],
    "SRE": ["sre", "site reliability", "slo", "sli", "prometheus", "grafana", "observability", "incident"],
    "Embedded": ["embedded", "firmware", "rtos", "microcontroller", "stm32", "esp32", "mqtt", "iot"],
    "Hardware": ["hardware", "pcb", "fpga", "vhdl", "verilog", "asic", "rtl", "circuit"],
    "Network Engineering": ["network", "bgp", "ospf", "vlan", "firewall", "cisco", "routing", "switching", "tcp/ip"],
}


def guess_level(years_experience: float | None) -> str:
    if years_experience is None:
        return "fresher"
    if years_experience < 1.5:
        return "fresher"
    if years_experience <= 3.0:
        return "junior"
    return "senior"


def infer_top_fields(
    skills: list[str],
    parsed_json: dict,
    db: Session,
    extractor: SkillExtractor,
    top_n: int = 3,
) -> list[FieldInference]:
    """Rank top departments using IDF-weighted job workbook tag profiles + project/title keyword hits."""
    norm_skills = {extractor.normalize_tag(s).lower() for s in skills if s.strip()}
    text_blob = " ".join(
        [
            str(parsed_json.get("summary") or ""),
            " ".join(parsed_json.get("projects") or []),
            " ".join(parsed_json.get("work_experience") or []),
            " ".join(parsed_json.get("internships") or []),
            str(parsed_json.get("raw_text") or "")[:3000],
        ]
    ).lower()

    active_jobs = db.query(Job.department, Job.skills_norm).filter(Job.active.is_(True)).all()
    dept_scores: dict[str, float] = defaultdict(float)
    dept_matched: dict[str, list[str]] = defaultdict(list)

    if active_jobs:
        # Build department tag profile weighted by IDF across departments
        dept_tag_counts: dict[str, Counter[str]] = defaultdict(Counter)
        dept_job_counts: Counter[str] = Counter()
        for dept, job_skills in active_jobs:
            dept_job_counts[dept] += 1
            for s in set(x.lower() for x in (job_skills or [])):
                dept_tag_counts[dept][s] += 1

        all_depts = list(dept_job_counts.keys())
        num_depts = max(1, len(all_depts))
        # Department frequency per tag
        tag_dept_freq: Counter[str] = Counter()
        for dept in all_depts:
            total = max(1, dept_job_counts[dept])
            for tag, count in dept_tag_counts[dept].items():
                if count / total >= 0.03 or count >= 2:
                    tag_dept_freq[tag] += 1

        for dept in all_depts:
            total = max(1, dept_job_counts[dept])
            weighted_matches: list[tuple[float, str]] = []
            for skill_low in norm_skills:
                count = dept_tag_counts[dept].get(skill_low, 0)
                if count > 0:
                    tf = count / total
                    idf = math.log((num_depts + 1) / (tag_dept_freq.get(skill_low, 1) + 1)) + 1.0
                    weight = tf * idf
                    weighted_matches.append((weight, skill_low))
            weighted_matches.sort(reverse=True)
            skill_score = sum(w for w, _ in weighted_matches)
            kw_hits = _keyword_hits(dept, text_blob)
            dept_scores[dept] = round(skill_score + 0.12 * kw_hits, 4)
            dept_matched[dept] = [extractor.normalize_tag(s) for _, s in weighted_matches[:6]]
    else:
        # Honest fallback using skills.json departments when workbook is not yet imported
        for skill in skills:
            canonical = extractor.normalize_tag(skill)
            for dept in extractor.departments_for(canonical):
                dept_scores[dept] += 1.0
                if canonical not in dept_matched[dept]:
                    dept_matched[dept].append(canonical)
        for dept in DEPARTMENT_KEYWORDS:
            kw_hits = _keyword_hits(dept, text_blob)
            if kw_hits:
                dept_scores[dept] += 0.35 * kw_hits

    ranked = sorted(dept_scores.items(), key=lambda kv: kv[1], reverse=True)
    results: list[FieldInference] = []
    source_note = "workbook skill profile" if active_jobs else "skill knowledge base (import job workbook for market-weighted ranking)"
    for dept, score in ranked[:top_n]:
        if score <= 0:
            continue
        matched = dept_matched.get(dept, [])[:5]
        kw_hits = _keyword_hits(dept, text_blob)
        parts = []
        if matched:
            parts.append(f"Matches {', '.join(matched)}")
        if kw_hits:
            parts.append(f"{kw_hits} keyword cue{'s' if kw_hits != 1 else ''} in your experience/projects")
        reason = "; ".join(parts) + f" (via {source_note})." if parts else f"Ranked via {source_note}."
        results.append(
            FieldInference(
                department=dept,
                score=round(score, 3),
                reason=reason,
                matched_skills=matched,
            )
        )
    return results


def _keyword_hits(department: str, text_blob: str) -> int:
    keywords = DEPARTMENT_KEYWORDS.get(department, [department.lower()])
    hits = 0
    for kw in keywords:
        if re.search(r"\b" + re.escape(kw.lower()) + r"\b", text_blob):
            hits += 1
    return hits


def compute_completeness(parsed_json: dict, skills: list[str], years_experience: float | None) -> int:
    checks = [
        bool(parsed_json.get("raw_text") and len(str(parsed_json.get("raw_text"))) >= 40),
        bool(skills),
        bool(parsed_json.get("education")),
        bool(parsed_json.get("projects") or parsed_json.get("work_experience") or parsed_json.get("internships")),
        years_experience is not None,
    ]
    return round((sum(checks) / len(checks)) * 100)


def build_profile_dict(profile, settings: Settings) -> dict:
    if profile is None:
        return {
            "id": None,
            "resume_filename": None,
            "parsed_json": {},
            "skills": [],
            "years_experience": None,
            "level_guess": "fresher",
            "level_override": None,
            "effective_level": "fresher",
            "preferred_region": "India",
            "fields": [],
            "completeness": 0,
            "updated_at": None,
            "has_profile": False,
        }
    effective = profile.level_override or profile.level_guess or "fresher"
    parsed_json = profile.parsed_json or {}
    edu_status = {"college_years": None, "graduation_year": None, "is_current_student": False, "internship_count": 0}
    try:
        pr = ParsedResume(**{**parsed_json, "raw_text": str(parsed_json.get("raw_text") or "")})
        edu_status = ResumeParser().estimate_education_status(pr)
    except Exception:
        pass
    return {
        "id": profile.id,
        "resume_filename": profile.resume_filename,
        "parsed_json": parsed_json,
        "skills": profile.skills_json or [],
        "years_experience": profile.years_experience,
        "level_guess": profile.level_guess or "fresher",
        "level_override": profile.level_override,
        "effective_level": effective,
        "preferred_region": profile.preferred_region or "India",
        "college_years": edu_status["college_years"],
        "graduation_year": edu_status["graduation_year"],
        "is_current_student": edu_status["is_current_student"],
        "internship_count": edu_status["internship_count"],
        "fields": profile.fields_json or [],
        "completeness": compute_completeness(parsed_json, profile.skills_json or [], profile.years_experience),
        "updated_at": profile.updated_at,
        "has_profile": True,
    }
