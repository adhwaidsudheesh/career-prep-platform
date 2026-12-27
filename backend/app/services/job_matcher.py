from __future__ import annotations

import math
from collections import Counter
from datetime import datetime, timedelta, timezone
from sklearn.feature_extraction.text import TfidfVectorizer
import numpy as np

from app.models.db_models import Job
from app.services.jd_parser import build_synthetic_jd
from app.services.skill_extractor import SkillExtractor


def _is_internship_job(job: Job) -> bool:
    st = (job.seniority_tag or "").lower()
    et = (job.employment_type or "").lower()
    tl = (job.title or "").lower()
    return "intern" in st or "intern" in et or "intern" in tl or "new grad" in tl or "trainee" in tl


def _level_fit(user_level: str, job_level: str, min_exp: float | None, job: Job | None = None) -> tuple[float, bool, bool]:
    """Return (level_score, is_stretch, is_over_level_senior)."""
    jl = (job_level or "").lower()
    st = ((job.seniority_tag if job else None) or "").lower()
    is_intern = _is_internship_job(job) if job else False
    is_junior_job = is_intern or "junior" in jl or "fresher" in jl or "entry" in jl
    is_senior_job = not is_intern and ("senior" in jl or "lead" in st or "staff" in st or "principal" in st or "c-level" in st)

    if user_level == "fresher":
        if is_intern:
            return 1.0, False, False
        if is_junior_job:
            return 0.95, False, False
        if is_senior_job and min_exp is not None and min_exp <= 2.0 and st not in {"principal", "staff", "c-level", "lead"}:
            return 0.5, True, False
        if not is_senior_job and min_exp is not None and min_exp <= 1.5:
            return 0.85, False, False
        return 0.0, False, True

    if user_level == "junior":
        if is_junior_job:
            return 0.9, False, False
        if is_senior_job and min_exp is not None and min_exp <= 3.0:
            return 0.65, min_exp > 2.0, False
        if is_senior_job and min_exp is None:
            return 0.35, True, False
        return 0.2, False, (is_senior_job and (min_exp or 0) >= 5.0)

    # senior
    if is_senior_job:
        return 1.0, False, False
    if is_junior_job:
        return 0.25, False, False
    return 0.7, False, False


def _region_fit(preferred_region: str, job_region: str | None) -> float:
    pref = (preferred_region or "Either").lower()
    jr = (job_region or "").lower()
    if pref == "either" or not pref:
        return 1.0
    if "india + global remote" in jr or "india+global" in jr:
        return 1.0
    if pref == "india":
        if "india" in jr:
            return 1.0
        if "global remote" in jr or "remote" in jr:
            return 0.55
        return 0.2
    if pref == "global remote":
        if "global remote" in jr or "remote" in jr:
            return 1.0
        if "india" in jr:
            return 0.3
        return 0.2
    return 0.5


def _field_fit(top_fields: list[dict], department: str) -> float:
    dept_low = (department or "").lower()
    for idx, f in enumerate(top_fields[:3]):
        if str(f.get("department", "")).lower() == dept_low:
            return [1.0, 0.7, 0.45][idx]
    return 0.0


def job_to_dict(job: Job, shortlist_map: dict[int, tuple[int, str]] | None = None) -> dict:
    sl = (shortlist_map or {}).get(job.id)
    skills_norm = job.skills_norm or []
    return {
        "id": job.id,
        "title": job.title,
        "company": job.company,
        "department": job.department,
        "level": job.level,
        "seniority_tag": job.seniority_tag,
        "min_exp": job.min_exp,
        "employment_type": job.employment_type,
        "work_mode": job.work_mode,
        "location": job.location,
        "region": job.region,
        "visa_sponsorship": job.visa_sponsorship,
        "relocation": job.relocation,
        "salary": job.salary,
        "company_type": job.company_type,
        "company_size": job.company_size,
        "skills_raw": job.skills_raw or [],
        "skills_norm": skills_norm,
        "source": job.source,
        "posting_status": job.posting_status,
        "posted_on": job.posted_on,
        "apply_url": job.apply_url,
        "active": job.active,
        "synthetic_jd": build_synthetic_jd(
            title=job.title,
            company=job.company,
            department=job.department,
            level=job.level,
            min_exp=job.min_exp,
            region=job.region,
            work_mode=job.work_mode,
            skills=skills_norm or job.skills_raw or [],
        ),
        "shortlist_id": sl[0] if sl else None,
        "shortlist_status": sl[1] if sl else None,
        "is_internship": _is_internship_job(job),
    }


def rank_jobs(
    jobs: list[Job],
    resume_text: str,
    resume_skills: list[str],
    effective_level: str,
    top_fields: list[dict],
    preferred_region: str,
    extractor: SkillExtractor,
    shortlist_map: dict[int, tuple[int, str]] | None = None,
    *,
    search: str | None = None,
    department: str | None = None,
    level: str | None = None,
    region: str | None = None,
    work_mode: str | None = None,
    posted_within_days: int | None = None,
    include_stale: bool = False,
    sort_by: str = "match",
) -> tuple[list[dict], dict]:
    """Rank active jobs using Section 7.2 formula and compute honest fresher/entry-level banner."""
    now = datetime.now(timezone.utc)
    candidate_jobs: list[Job] = []
    for job in jobs:
        if not job.active:
            continue
        if not include_stale and (job.posting_status or "").lower() == "stale":
            continue
        candidate_jobs.append(job)

    if not candidate_jobs:
        return [], {
            "show": False,
            "message": "",
            "entry_level_in_region": 0,
            "stretch_count": 0,
            "global_remote_count": 0,
        }

    # Compute IDF weights over all candidate jobs' normalized skills
    n_docs = len(candidate_jobs)
    df: Counter[str] = Counter()
    for job in candidate_jobs:
        for s in set(x.lower() for x in (job.skills_norm or [])):
            df[s] += 1

    def idf(skill_low: str) -> float:
        return math.log((n_docs + 1) / (df.get(skill_low, 0) + 1)) + 1.0

    # TF-IDF text similarity: resume text vs (title + department + skills)
    resume_query = (resume_text or "")[:6000]
    if resume_skills:
        resume_query = resume_query + " " + " ".join(resume_skills)
    job_docs = [
        f"{j.title} {j.department} {' '.join(j.skills_norm or [])} {' '.join(j.skills_raw or [])}"
        for j in candidate_jobs
    ]
    text_sims = np.zeros(len(candidate_jobs), dtype=float)
    if resume_query.strip():
        try:
            vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True, min_df=1)
            mat = vec.fit_transform([resume_query] + job_docs)
            text_sims = np.clip((mat[0] @ mat[1:].T).toarray()[0], 0.0, 1.0)
        except ValueError:
            pass

    resume_skill_map = {extractor.normalize_tag(s).lower(): extractor.normalize_tag(s) for s in resume_skills if s.strip()}
    resume_skill_set = set(resume_skill_map.keys())

    # Apply banner stats over unfiltered candidate pool for fresher/junior users
    entry_in_pref = 0
    stretch_pool = 0
    global_remote_pool = 0
    pref_low = (preferred_region or "India").lower()

    scored_items: list[dict] = []
    cutoff = now - timedelta(days=posted_within_days) if posted_within_days and posted_within_days > 0 else None

    for idx, job in enumerate(candidate_jobs):
        jl_low = (job.level or "").lower()
        jr_low = (job.region or "").lower()
        is_entry = "junior" in jl_low or "fresher" in jl_low or "entry" in jl_low
        in_pref_region = (
            pref_low == "either"
            or (pref_low == "india" and "india" in jr_low)
            or (pref_low == "global remote" and "global remote" in jr_low)
        )
        level_score, is_stretch, is_over_level = _level_fit(effective_level, job.level, job.min_exp, job)

        if is_entry and in_pref_region:
            entry_in_pref += 1
        if is_stretch:
            stretch_pool += 1
        if "global remote" in jr_low:
            global_remote_pool += 1

        # Filters
        if department and job.department.lower() != department.lower():
            continue
        if level:
            if level.lower() == "intern":
                if not _is_internship_job(job):
                    continue
            elif job.level.lower() != level.lower():
                continue
        if region and (job.region or "").lower() != region.lower():
            continue
        if work_mode and (job.work_mode or "").lower() != work_mode.lower():
            continue
        if cutoff and job.posted_on:
            posted = job.posted_on if job.posted_on.tzinfo else job.posted_on.replace(tzinfo=timezone.utc)
            if posted < cutoff:
                continue
        if search:
            q = search.lower()
            hay = f"{job.title} {job.company} {job.department} {' '.join(job.skills_norm or [])} {' '.join(job.skills_raw or [])}".lower()
            if q not in hay:
                continue

        job_skills = list(job.skills_norm or [])
        limited_data = len(job_skills) == 0
        matched: list[str] = []
        missing: list[str] = []

        if not limited_data:
            total_w = 0.0
            match_w = 0.0
            for s in job_skills:
                sl = s.lower()
                w = idf(sl)
                total_w += w
                if sl in resume_skill_set:
                    match_w += w
                    matched.append(s)
                else:
                    missing.append(s)
            # Mild Bayesian smoothing so a 1-2 tag Senior posting doesn't score 100% skill match
            smoothing = 1.6 if len(job_skills) <= 3 else 0.0
            skill_score = match_w / (total_w + smoothing) if total_w > 0 else 0.0
        else:
            skill_score = 0.0

        text_score = float(text_sims[idx])
        field_score = _field_fit(top_fields, job.department)
        region_score = _region_fit(preferred_region, job.region)

        if limited_data:
            # Rank jobs with no skills on text_similarity + field_fit only
            raw_score = 0.65 * text_score + 0.35 * field_score
        else:
            raw_score = (
                0.50 * skill_score
                + 0.20 * text_score
                + 0.15 * field_score
                + 0.10 * level_score
                + 0.05 * region_score
            )
            # Prevent Senior 3+/5+/10+ yr roles from outranking eligible fresher/intern roles
            if is_over_level and effective_level == "fresher":
                raw_score *= 0.55
            elif is_over_level and effective_level == "junior":
                raw_score *= 0.72

        reason = _build_reason(
            matched=matched,
            missing=missing,
            total_skills=len(job_skills),
            limited_data=limited_data,
            job_level=job.level,
            is_stretch=is_stretch,
            is_internship=_is_internship_job(job),
            region=job.region,
            department=job.department,
            field_score=field_score,
        )

        item = job_to_dict(job, shortlist_map)
        item.update(
            {
                "match_score": round(raw_score * 100, 1),
                "skill_match_score": round(skill_score * 100, 1),
                "text_similarity_score": round(text_score * 100, 1),
                "field_fit_score": round(field_score * 100, 1),
                "level_fit_score": round(level_score * 100, 1),
                "region_fit_score": round(region_score * 100, 1),
                "matched_skills": matched,
                "missing_skills": missing,
                "reason": reason,
                "is_stretch": is_stretch,
                "limited_data": limited_data,
            }
        )
        scored_items.append(item)

    if sort_by == "date":
        scored_items.sort(
            key=lambda x: (
                x["posted_on"].timestamp() if x["posted_on"] else 0.0,
                x["match_score"],
            ),
            reverse=True,
        )
    else:
        scored_items.sort(key=lambda x: (x["match_score"], x["skill_match_score"]), reverse=True)

    show_banner = effective_level in {"fresher", "junior"} and entry_in_pref < 150
    banner_msg = ""
    if show_banner:
        region_label = preferred_region if preferred_region != "Either" else "your preferred region"
        banner_msg = (
            f"Only {entry_in_pref} entry-level role{'s' if entry_in_pref != 1 else ''} match {region_label} "
            f"in the current workbook. Showing stretch roles ({stretch_pool}) and Global Remote ({global_remote_pool}) too."
        )

    return scored_items, {
        "show": show_banner,
        "message": banner_msg,
        "entry_level_in_region": entry_in_pref,
        "stretch_count": stretch_pool,
        "global_remote_count": global_remote_pool,
    }


def _build_reason(
    matched: list[str],
    missing: list[str],
    total_skills: int,
    limited_data: bool,
    job_level: str,
    is_stretch: bool,
    is_internship: bool,
    region: str | None,
    department: str,
    field_score: float,
) -> str:
    parts: list[str] = []
    if limited_data:
        parts.append("Limited skill data in workbook; ranked by title/department text similarity.")
    elif matched:
        shown = ", ".join(matched[:4])
        extra = f" (+{len(matched) - 4} more)" if len(matched) > 4 else ""
        parts.append(f"Matches {shown}{extra} ({len(matched)} of {total_skills} skills).")
    else:
        parts.append(f"No exact skill tag overlap (0 of {total_skills} skills).")

    if missing and not limited_data:
        miss_shown = ", ".join(missing[:3])
        parts.append(f"Missing: {miss_shown}.")
    if field_score >= 0.7:
        parts.append(f"Top field fit: {department}.")
    if is_stretch:
        parts.append("Stretch role (Senior tag, <=2 yrs exp).")
    elif is_internship:
        parts.append("Internship / new grad.")
    elif "junior" in (job_level or "").lower() or "fresher" in (job_level or "").lower():
        parts.append("Entry-level.")
    if region:
        parts.append(f"{region}.")
    return " ".join(parts)
