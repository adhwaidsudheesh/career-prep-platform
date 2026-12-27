export type ExperienceLevel = 'fresher' | 'junior' | 'senior';
export type ShortlistStatus = 'saved' | 'applied' | 'interviewing' | 'rejected' | 'offer';
export type RegionPreference = 'India' | 'Global Remote' | 'Either';

export interface User {
  id: number;
  email: string;
  name: string;
  created_at: string;
  is_admin: boolean;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  expires_at: string;
  remember_me: boolean;
  user: User;
}

export interface FieldInference {
  department: string;
  score: number;
  reason: string;
  matched_skills: string[];
}

export interface ParsedResume {
  name?: string | null;
  email?: string | null;
  phone?: string | null;
  linkedin?: string | null;
  github?: string | null;
  summary?: string | null;
  skills: string[];
  education: string[];
  work_experience: string[];
  internships: string[];
  projects: string[];
  certifications: string[];
  achievements: string[];
  raw_text?: string;
}

export interface Profile {
  id: number | null;
  resume_filename: string | null;
  parsed_json: Partial<ParsedResume>;
  skills: string[];
  years_experience: number | null;
  level_guess: ExperienceLevel;
  level_override: ExperienceLevel | null;
  effective_level: ExperienceLevel;
  preferred_region: RegionPreference;
  college_years?: string | null;
  graduation_year?: number | null;
  is_current_student?: boolean;
  internship_count?: number;
  fields: FieldInference[];
  completeness: number;
  updated_at: string | null;
  has_profile: boolean;
}

export interface JobItem {
  id: number;
  title: string;
  company: string;
  department: string;
  level: string;
  seniority_tag?: string | null;
  min_exp?: number | null;
  employment_type?: string | null;
  work_mode?: string | null;
  location?: string | null;
  region?: string | null;
  salary?: string | null;
  company_type?: string | null;
  company_size?: string | null;
  skills_raw: string[];
  skills_norm: string[];
  source?: string | null;
  posting_status: string;
  posted_on?: string | null;
  apply_url: string;
  active: boolean;
  synthetic_jd: string;
  shortlist_id?: number | null;
  shortlist_status?: ShortlistStatus | null;
  is_internship?: boolean;
}

export interface MatchedJobItem extends JobItem {
  match_score: number;
  skill_match_score: number;
  text_similarity_score: number;
  field_fit_score: number;
  level_fit_score: number;
  region_fit_score: number;
  matched_skills: string[];
  missing_skills: string[];
  reason: string;
  is_stretch: boolean;
  limited_data: boolean;
}

export interface JobMatchBanner {
  show: boolean;
  message: string;
  entry_level_in_region: number;
  stretch_count: number;
  global_remote_count: number;
}

export interface JobsFilterMeta {
  departments: string[];
  levels: string[];
  regions: string[];
  work_modes: string[];
  total_active_jobs: number;
}

export interface JobMatchesResponse {
  items: MatchedJobItem[];
  total: number;
  page: number;
  page_size: number;
  effective_level: string;
  preferred_region: string;
  banner: JobMatchBanner;
  meta: JobsFilterMeta;
}

export interface ShortlistItem {
  id: number;
  job_id: number;
  status: ShortlistStatus;
  created_at: string;
  job: JobItem;
}

export interface ImportSummary {
  rows_per_sheet: Record<string, number>;
  total_rows: number;
  unique_urls: number;
  inserted: number;
  updated: number;
  deactivated: number;
  no_skills_count: number;
  duplicates_skipped: number;
}

export interface MatchedSkill {
  skill: string;
  confidence: number;
  evidence: string;
  category?: string | null;
}

export interface PartialMatch {
  skill: string;
  confidence: number;
  resume_evidence: string;
  jd_requirement: string;
  recommendation: string;
}

export interface MissingSkill {
  skill: string;
  importance: 'high' | 'medium' | 'low';
  reason: string;
  recommendation: string;
  category?: string | null;
}

export interface GapItem {
  requirement: string;
  resume_evidence?: string | null;
  match_level: 'strong' | 'partial' | 'weak' | 'gap';
  gap: string;
  recommendation: string;
  similarity: number;
}

export interface Recommendation {
  priority: 'high' | 'medium' | 'low';
  title: string;
  rationale: string;
  action: string;
}

export interface ResumeImprovement {
  area: string;
  current_evidence?: string | null;
  suggestion: string;
  rationale: string;
}

export interface InterviewQuestion {
  category: string;
  difficulty: string;
  question: string;
  why_asked: string;
  concepts_to_study: string[];
  expected_answer_points: string[];
}

export interface AnalysisResponse {
  analysis_id: string;
  db_id?: number | null;
  job_id?: number | null;
  jd_title?: string | null;
  created_at?: string | null;
  label: string;
  overall_score: number;
  scores: {
    skills: number;
    experience: number;
    education: number;
    responsibilities: number;
    semantic_similarity: number;
  };
  matched_skills: MatchedSkill[];
  partial_matches: PartialMatch[];
  missing_skills: MissingSkill[];
  experience_gaps: GapItem[];
  education_gaps: GapItem[];
  responsibility_gaps: GapItem[];
  recommendations: Recommendation[];
  resume_improvements: ResumeImprovement[];
  interview_questions: InterviewQuestion[];
}

export interface AnalysisSummary {
  id: number;
  job_id?: number | null;
  jd_title?: string | null;
  score: number;
  created_at: string;
  label: string;
}

export interface HealthInfo {
  status: string;
  app_env: string;
  active_jobs: number;
  skills_kb_count: number;
  enable_code_runner: boolean;
}

export interface InterviewAnswerEvaluation {
  label: string;
  score: number;
  breakdown: {
    relevance: number;
    coverage: number;
    delivery: number;
    length: number;
  };
  metrics: {
    word_count: number;
    wpm: number | null;
    filler_count: number;
    hedge_count: number;
    star_hits: string[];
    has_example?: boolean;
    has_number?: boolean;
    input_mode: 'voice' | 'text';
  };
  strengths: string[];
  missing_points: string[];
  rewrite_tip: string;
  model_answer_outline: string;
}

export interface InterviewAnswerRecord {
  question_index: number;
  transcript: string;
  duration_seconds: number | null;
  input_mode: 'voice' | 'text';
  submitted_at: string;
  evaluation: InterviewAnswerEvaluation;
}

export interface InterviewReport {
  label: string;
  overall_score: number;
  answered_count: number;
  total_questions: number;
  category_scores: { category: string; average_score: number; count: number }[];
  strengths: string[];
  weak_areas: { category: string; average_score: number; count: number }[];
  top_practice: string[];
}

export interface InterviewSessionDetail {
  id: number;
  job_id?: number | null;
  jd_text: string;
  mode: string;
  questions: InterviewQuestion[];
  answers: InterviewAnswerRecord[];
  report: InterviewReport | null;
  overall_score: number | null;
  created_at: string;
}

export interface InterviewSessionSummary {
  id: number;
  job_id?: number | null;
  mode: string;
  question_count: number;
  answered_count: number;
  overall_score: number | null;
  jd_preview: string;
  created_at: string;
}

export interface OAProblemSummary {
  id: number;
  slug: string;
  title: string;
  difficulty: string;
  language: 'python' | 'sql';
  topics: string[];
  company_tag?: string | null;
  note: string;
  recommended: boolean;
  matched_topics: string[];
  solved: boolean;
}

export interface OAProblemDetail extends OAProblemSummary {
  statement: string;
  constraints: string;
  examples: { input: string; output: string; explanation?: string }[];
  starter_code: string;
  sample_count: number;
  hidden_count: number;
  recent_submissions: {
    id: number;
    passed: number;
    total: number;
    runtime_ms: number;
    created_at: string;
  }[];
}

export interface OATestCaseResult {
  index: number;
  hidden: boolean;
  passed: boolean;
  runtime_ms: number;
  timed_out?: boolean;
  error: string | null;
  expected: string | null;
  actual: string | null;
}

export interface OARunResponse {
  passed: number;
  total: number;
  all_passed: boolean;
  runtime_ms: number;
  results: OATestCaseResult[];
  submission_id?: number;
}

export interface OASubmissionSummary {
  id: number;
  problem_slug: string;
  problem_title: string;
  difficulty: string;
  topics: string[];
  passed: number;
  total: number;
  runtime_ms: number;
  created_at: string;
}

export interface RoadmapDepartment {
  department: string;
  job_count: number;
  curated: boolean;
}

export interface RoadmapPlanSummary {
  id: number;
  kind: 'career' | 'countdown';
  department: string | null;
  job_id: number | null;
  days: number;
  title: string;
  done_items: number;
  total_items: number;
  progress_pct: number;
  created_at: string;
}

export interface RoadmapPlanDetail {
  id: number;
  kind: 'career' | 'countdown';
  department: string | null;
  job_id: number | null;
  days: number;
  plan: any;
  progress: Record<string, boolean>;
  done_items: number;
  total_items: number;
  progress_pct: number;
  created_at: string;
}

export interface ProgressSummary {
  profile: {
    has_profile: boolean;
    completeness: number;
    skills_count: number;
    effective_level: string;
    college_years: string | null;
    internship_count: number;
    top_fields: string[];
  };
  shortlist: {
    total: number;
    by_status: Record<string, number>;
  };
  analyses: {
    count: number;
    average_score: number | null;
    recent: { id: number; jd_title: string | null; score: number; created_at: string }[];
  };
  interviews: {
    total_sessions: number;
    completed_sessions: number;
    trend: { id: number; date: string; score: number; label: string }[];
  };
  oa: {
    total_submissions: number;
    unique_solved: number;
    total_problems: number;
    solved_by_topic: { topic: string; count: number }[];
  };
  roadmaps: RoadmapPlanSummary[];
}
