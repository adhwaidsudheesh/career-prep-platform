from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import get_current_user
from app.db.database import get_db
from app.models.db_models import (
    Analysis,
    InterviewSession,
    OASubmission,
    Profile,
    ProfileHistory,
    RoadmapPlan,
    Shortlist,
    User,
)
from app.models.schemas import ProfileResponse, ProfileTextUploadRequest, ProfileUpdateRequest
from app.services.document_loader import DocumentParsingError, extract_upload_text
from app.services.profile_service import build_profile_dict, guess_level, infer_top_fields
from app.services.resume_parser import ResumeParser
from app.services.skill_extractor import SkillExtractor

router = APIRouter(prefix="/profile", tags=["profile"])


def _save_parsed_profile(
    *,
    user: User,
    raw_text: str,
    filename: str | None,
    db: Session,
    settings: Settings,
) -> Profile:
    if len(raw_text.strip()) < 20:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Resume text is too short. Upload a readable file or paste at least 20 characters.",
        )
    parser = ResumeParser()
    extractor = SkillExtractor(settings.skill_kb_path)
    parsed = parser.parse(raw_text[: settings.max_text_chars])
    extracted_skills = [s["name"] for s in extractor.extract(parsed.raw_text)]
    # Also include user-listed skills normalized through KB if not already present
    seen = {s.lower() for s in extracted_skills}
    for s in parsed.skills:
        norm = extractor.normalize_tag(s)
        if norm and len(norm) <= 40 and norm.lower() not in seen and extractor.category_for(norm):
            seen.add(norm.lower())
            extracted_skills.append(norm)
    extracted_skills.sort()

    years_exp = parser.estimate_years_experience(parsed)
    lvl_guess = guess_level(years_exp)
    parsed_dict = parsed.model_dump()
    fields = [f.model_dump() for f in infer_top_fields(extracted_skills, parsed_dict, db, extractor)]

    profile = db.query(Profile).filter(Profile.user_id == user.id).first()
    if profile:
        # Archive previous version before overwriting
        db.add(
            ProfileHistory(
                user_id=user.id,
                resume_filename=profile.resume_filename,
                parsed_json=profile.parsed_json or {},
                skills_json=profile.skills_json or [],
                years_experience=profile.years_experience,
                level_guess=profile.level_guess,
                fields_json=profile.fields_json or [],
            )
        )
        profile.resume_filename = filename
        profile.parsed_json = parsed_dict
        profile.skills_json = extracted_skills
        profile.years_experience = years_exp
        profile.level_guess = lvl_guess
        profile.fields_json = fields
    else:
        profile = Profile(
            user_id=user.id,
            resume_filename=filename,
            parsed_json=parsed_dict,
            skills_json=extracted_skills,
            years_experience=years_exp,
            level_guess=lvl_guess,
            preferred_region="India",
            fields_json=fields,
        )
        db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


@router.get("", response_model=ProfileResponse)
def get_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ProfileResponse:
    profile = db.query(Profile).filter(Profile.user_id == current_user.id).first()
    return ProfileResponse(**build_profile_dict(profile, settings))


@router.post("/upload", response_model=ProfileResponse)
async def upload_profile_resume(
    file: UploadFile | None = File(default=None),
    resume_text: str | None = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ProfileResponse:
    if file is not None and file.filename:
        try:
            text = await extract_upload_text(file, settings.max_upload_bytes)
        except DocumentParsingError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        filename = file.filename
    elif resume_text and resume_text.strip():
        text = resume_text
        filename = "pasted_resume.txt"
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide a PDF/DOCX/TXT file or paste resume text.",
        )

    profile = _save_parsed_profile(user=current_user, raw_text=text, filename=filename, db=db, settings=settings)
    return ProfileResponse(**build_profile_dict(profile, settings))


@router.post("/text", response_model=ProfileResponse)
def upload_profile_text(
    payload: ProfileTextUploadRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ProfileResponse:
    profile = _save_parsed_profile(
        user=current_user,
        raw_text=payload.resume_text,
        filename=payload.filename,
        db=db,
        settings=settings,
    )
    return ProfileResponse(**build_profile_dict(profile, settings))


@router.put("", response_model=ProfileResponse)
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ProfileResponse:
    extractor = SkillExtractor(settings.skill_kb_path)
    profile = db.query(Profile).filter(Profile.user_id == current_user.id).first()
    if not profile:
        profile = Profile(
            user_id=current_user.id,
            parsed_json={},
            skills_json=[],
            level_guess="fresher",
            preferred_region="India",
            fields_json=[],
        )
        db.add(profile)

    parsed_json = dict(profile.parsed_json or {})
    if payload.education is not None:
        parsed_json["education"] = [x.strip() for x in payload.education if x.strip()]
    if payload.work_experience is not None:
        parsed_json["work_experience"] = [x.strip() for x in payload.work_experience if x.strip()]
    if payload.internships is not None:
        parsed_json["internships"] = [x.strip() for x in payload.internships if x.strip()]
    if payload.projects is not None:
        parsed_json["projects"] = [x.strip() for x in payload.projects if x.strip()]
    if payload.summary is not None:
        parsed_json["summary"] = payload.summary.strip()
    if payload.raw_text is not None:
        parsed_json["raw_text"] = payload.raw_text.strip()[: settings.max_text_chars]

    if payload.skills is not None:
        profile.skills_json = extractor.normalize_tags(payload.skills)
    if payload.years_experience is not None:
        profile.years_experience = payload.years_experience
        profile.level_guess = guess_level(payload.years_experience)
    if payload.level_override is not None:
        profile.level_override = payload.level_override
    if payload.preferred_region is not None:
        profile.preferred_region = payload.preferred_region

    profile.parsed_json = parsed_json
    profile.fields_json = [
        f.model_dump() for f in infer_top_fields(profile.skills_json or [], parsed_json, db, extractor)
    ]

    db.commit()
    db.refresh(profile)
    return ProfileResponse(**build_profile_dict(profile, settings))


@router.delete("/me", status_code=status.HTTP_200_OK)
def delete_my_data(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Privacy endpoint: permanently delete the current user's profile, history, and account."""
    uid = current_user.id
    db.query(ProfileHistory).filter(ProfileHistory.user_id == uid).delete()
    db.query(Profile).filter(Profile.user_id == uid).delete()
    db.query(Shortlist).filter(Shortlist.user_id == uid).delete()
    db.query(Analysis).filter(Analysis.user_id == uid).delete()
    db.query(InterviewSession).filter(InterviewSession.user_id == uid).delete()
    db.query(OASubmission).filter(OASubmission.user_id == uid).delete()
    db.query(RoadmapPlan).filter(RoadmapPlan.user_id == uid).delete()
    db.delete(current_user)
    db.commit()
    return {"deleted": True, "message": "Your account, profile, and all saved history have been permanently deleted."}
