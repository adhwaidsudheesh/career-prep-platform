from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field


MatchLevel = Literal["strong", "partial", "weak", "gap"]
Priority = Literal["high", "medium", "low"]
Difficulty = Literal["easy", "medium", "hard"]
ExperienceLevel = Literal["fresher", "junior", "senior"]
ShortlistStatus = Literal["saved", "applied", "interviewing", "rejected", "offer"]
RegionPreference = Literal["India", "Global Remote", "Either"]


# --- Auth ---

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=160)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = False


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    created_at: datetime
    is_admin: bool = False


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    remember_me: bool
    user: UserResponse


# --- Reused Resume / JD / Gap Analyzer Schemas ---

class ParsedResume(BaseModel):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    linkedin: str | None = None
    github: str | None = None
    summary: str | None = None
    skills: list[str] = Field(default_factory=list)
    education: list[str] = Field(default_factory=list)
    work_experience: list[str] = Field(default_factory=list)
    internships: list[str] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    raw_text: str
    sections: dict[str, str] = Field(default_factory=dict)


class ParsedJD(BaseModel):
    job_title: str | None = None
    company: str | None = None
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    education_requirements: list[str] = Field(default_factory=list)
    experience_requirements: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    tools_technologies: list[str] = Field(default_factory=list)
    soft_skills: list[str] = Field(default_factory=list)
    domain_knowledge: list[str] = Field(default_factory=list)
    mandatory_requirements: list[str] = Field(default_factory=list)
    preferred_requirements: list[str] = Field(default_factory=list)
    raw_text: str
    sections: dict[str, str] = Field(default_factory=dict)


class Evidence(BaseModel):
    source: str
    section: str
    text: str
    similarity: float | None = None


class MatchedSkill(BaseModel):
    skill: str
    confidence: float
    evidence: str
    category: str | None = None


class PartialMatch(BaseModel):
    skill: str
    confidence: float
    resume_evidence: str
    jd_requirement: str
    recommendation: str


class MissingSkill(BaseModel):
    skill: str
    importance: Priority
    reason: str
    recommendation: str
    category: str | None = None


class GapItem(BaseModel):
    requirement: str
    resume_evidence: str | None = None
    match_level: MatchLevel
    gap: str
    recommendation: str
    similarity: float


class Recommendation(BaseModel):
    priority: Priority
    title: str
    rationale: str
    action: str
    evidence: list[Evidence] = Field(default_factory=list)


class ResumeImprovement(BaseModel):
    area: str
    current_evidence: str | None = None
    suggestion: str
    rationale: str


class InterviewQuestion(BaseModel):
    category: Literal["technical", "behavioral", "project", "role-specific", "skill-gap"]
    difficulty: Difficulty
    question: str
    why_asked: str
    concepts_to_study: list[str] = Field(default_factory=list)
    expected_answer_points: list[str] = Field(default_factory=list)


class ScoreBreakdown(BaseModel):
    skills: int
    experience: int
    education: int
    responsibilities: int
    semantic_similarity: int


class AnalysisResponse(BaseModel):
    analysis_id: str
    db_id: int | None = None
    job_id: int | None = None
    jd_title: str | None = None
    created_at: datetime | None = None
    label: str = "AI-generated job fit estimate"
    overall_score: int
    scores: ScoreBreakdown
    matched_skills: list[MatchedSkill]
    partial_matches: list[PartialMatch]
    missing_skills: list[MissingSkill]
    experience_gaps: list[GapItem]
    education_gaps: list[GapItem]
    responsibility_gaps: list[GapItem]
    recommendations: list[Recommendation]
    resume_improvements: list[ResumeImprovement]
    interview_questions: list[InterviewQuestion]
    retrieved_context: list[Evidence]
    parsed_resume: ParsedResume
    parsed_jd: ParsedJD


class AnalyzeRequest(BaseModel):
    resume_text: str | None = None
    jd_text: str | None = Field(default=None, max_length=60000)
    job_id: int | None = None


class AnalysisSummary(BaseModel):
    id: int
    job_id: int | None = None
    jd_title: str | None = None
    score: int
    created_at: datetime
    label: str = "AI-generated job fit estimate"


# --- Profile ---

class FieldInference(BaseModel):
    department: str
    score: float
    reason: str
    matched_skills: list[str] = Field(default_factory=list)


class ProfileResponse(BaseModel):
    id: int | None = None
    resume_filename: str | None = None
    parsed_json: dict[str, Any] = Field(default_factory=dict)
    skills: list[str] = Field(default_factory=list)
    years_experience: float | None = None
    level_guess: str = "fresher"
    level_override: str | None = None
    effective_level: str = "fresher"
    preferred_region: str = "India"
    college_years: str | None = None
    graduation_year: int | None = None
    is_current_student: bool = False
    internship_count: int = 0
    fields: list[FieldInference] = Field(default_factory=list)
    completeness: int = 0
    updated_at: datetime | None = None
    has_profile: bool = False


class ProfileUpdateRequest(BaseModel):
    skills: list[str] | None = None
    years_experience: float | None = Field(default=None, ge=0, le=50)
    level_override: ExperienceLevel | None = None
    preferred_region: RegionPreference | None = None
    education: list[str] | None = None
    work_experience: list[str] | None = None
    internships: list[str] | None = None
    projects: list[str] | None = None
    summary: str | None = None
    raw_text: str | None = None


class ProfileTextUploadRequest(BaseModel):
    resume_text: str = Field(min_length=20, max_length=60000)
    filename: str = "pasted_resume.txt"


# --- Jobs & Shortlist ---

class JobItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    company: str
    department: str
    level: str
    seniority_tag: str | None = None
    min_exp: float | None = None
    employment_type: str | None = None
    work_mode: str | None = None
    location: str | None = None
    region: str | None = None
    visa_sponsorship: str | None = None
    relocation: str | None = None
    salary: str | None = None
    company_type: str | None = None
    company_size: str | None = None
    skills_raw: list[str] = Field(default_factory=list)
    skills_norm: list[str] = Field(default_factory=list)
    source: str | None = None
    posting_status: str = "Fresh"
    posted_on: datetime | None = None
    apply_url: str
    active: bool = True
    synthetic_jd: str = ""
    shortlist_id: int | None = None
    shortlist_status: str | None = None
    is_internship: bool = False


class MatchedJobItem(JobItem):
    match_score: float = 0.0
    skill_match_score: float = 0.0
    text_similarity_score: float = 0.0
    field_fit_score: float = 0.0
    level_fit_score: float = 0.0
    region_fit_score: float = 0.0
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    reason: str = ""
    is_stretch: bool = False
    limited_data: bool = False


class JobMatchBanner(BaseModel):
    show: bool = False
    message: str = ""
    entry_level_in_region: int = 0
    stretch_count: int = 0
    global_remote_count: int = 0


class JobsFilterMeta(BaseModel):
    departments: list[str] = Field(default_factory=list)
    levels: list[str] = Field(default_factory=list)
    regions: list[str] = Field(default_factory=list)
    work_modes: list[str] = Field(default_factory=list)
    total_active_jobs: int = 0


class JobListResponse(BaseModel):
    items: list[JobItem]
    total: int
    page: int
    page_size: int
    meta: JobsFilterMeta


class JobMatchesResponse(BaseModel):
    items: list[MatchedJobItem]
    total: int
    page: int
    page_size: int
    effective_level: str
    preferred_region: str
    banner: JobMatchBanner
    meta: JobsFilterMeta


class ImportSummaryResponse(BaseModel):
    rows_per_sheet: dict[str, int]
    total_rows: int
    unique_urls: int
    inserted: int
    updated: int
    deactivated: int
    no_skills_count: int
    duplicates_skipped: int


class ShortlistCreateRequest(BaseModel):
    job_id: int
    status: ShortlistStatus = "saved"


class ShortlistUpdateRequest(BaseModel):
    status: ShortlistStatus


class ShortlistItem(BaseModel):
    id: int
    job_id: int
    status: str
    created_at: datetime
    job: JobItem


# --- Health ---

class HealthResponse(BaseModel):
    status: str
    app_env: str
    active_jobs: int
    skills_kb_count: int
    enable_code_runner: bool
    services: dict[str, Any]


# --- Day 2: Interview Room & OA Arena ---

class InterviewStartRequest(BaseModel):
    resume_text: str | None = None
    jd_text: str | None = Field(default=None, max_length=60000)
    job_id: int | None = None
    mode: Literal["mock", "oa"] = "mock"


class InterviewAnswerRequest(BaseModel):
    question_index: int = Field(ge=0, le=30)
    transcript: str = Field(max_length=15000)
    duration_seconds: float | None = Field(default=None, ge=0, le=3600)
    input_mode: Literal["voice", "text"] = "text"


class InterviewSessionSummary(BaseModel):
    id: int
    job_id: int | None = None
    mode: str
    question_count: int
    answered_count: int
    overall_score: float | None = None
    jd_preview: str
    created_at: datetime


class InterviewSessionDetail(BaseModel):
    id: int
    job_id: int | None = None
    jd_text: str
    mode: str
    questions: list[dict[str, Any]]
    answers: list[dict[str, Any]]
    report: dict[str, Any] | None = None
    overall_score: float | None = None
    created_at: datetime


class OAProblemSummary(BaseModel):
    id: int
    slug: str
    title: str
    difficulty: str
    language: str
    topics: list[str]
    company_tag: str | None = None
    note: str = "Original practice problem. Not a verified past question."
    recommended: bool = False
    matched_topics: list[str] = Field(default_factory=list)
    solved: bool = False


class OAProblemDetail(OAProblemSummary):
    statement: str
    constraints: str
    examples: list[dict[str, Any]]
    starter_code: str
    sample_count: int
    hidden_count: int
    recent_submissions: list[dict[str, Any]] = Field(default_factory=list)


class OACodeRequest(BaseModel):
    slug: str
    code: str = Field(max_length=40000)


class OASubmissionSummary(BaseModel):
    id: int
    problem_slug: str
    problem_title: str
    difficulty: str
    topics: list[str]
    passed: int
    total: int
    runtime_ms: float
    created_at: datetime


# --- Day 3: Roadmaps ---

class CareerRoadmapRequest(BaseModel):
    department: str | None = None
    days: int = Field(default=90, ge=30, le=365)


class CountdownRoadmapRequest(BaseModel):
    days: int = Field(ge=1, le=60)
    job_id: int | None = None
    jd_text: str | None = Field(default=None, max_length=60000)


class RoadmapProgressUpdateRequest(BaseModel):
    progress: dict[str, bool]


class RoadmapPlanSummary(BaseModel):
    id: int
    kind: str
    department: str | None = None
    job_id: int | None = None
    days: int
    title: str
    done_items: int
    total_items: int
    progress_pct: int
    created_at: datetime


class RoadmapPlanDetail(BaseModel):
    id: int
    kind: str
    department: str | None = None
    job_id: int | None = None
    days: int
    plan: dict[str, Any]
    progress: dict[str, bool]
    done_items: int
    total_items: int
    progress_pct: int
    created_at: datetime
