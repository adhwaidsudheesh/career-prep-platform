import type {
  AnalysisResponse,
  AnalysisSummary,
  AuthResponse,
  ExperienceLevel,
  HealthInfo,
  ImportSummary,
  InterviewAnswerRecord,
  InterviewSessionDetail,
  InterviewSessionSummary,
  JobItem,
  JobMatchesResponse,
  OAProblemDetail,
  OAProblemSummary,
  OARunResponse,
  OASubmissionSummary,
  Profile,
  ProgressSummary,
  RegionPreference,
  RoadmapDepartment,
  RoadmapPlanDetail,
  RoadmapPlanSummary,
  ShortlistItem,
  ShortlistStatus,
  User,
} from './types';

const TOKEN_KEY = 'career_notebook_token';
const BASE = '/api';

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string, rememberMe: boolean): void {
  localStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(TOKEN_KEY);
  if (rememberMe) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    sessionStorage.setItem(TOKEN_KEY, token);
  }
}

export function clearStoredToken(): void {
  localStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has('Content-Type') && options.body) {
    headers.set('Content-Type', 'application/json');
  }
  const resp = await fetch(`${BASE}${path}`, { ...options, headers });
  if (resp.status === 204) {
    return undefined as unknown as T;
  }
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    const detail = typeof data?.detail === 'string' ? data.detail : `Request failed (${resp.status})`;
    throw new Error(detail);
  }
  return data as T;
}

export const api = {
  // Auth
  register(name: string, email: string, password: string) {
    return request<AuthResponse>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ name, email, password }),
    });
  },
  login(email: string, password: string, remember_me: boolean) {
    return request<AuthResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password, remember_me }),
    });
  },
  me() {
    return request<User>('/auth/me');
  },

  // Profile
  getProfile() {
    return request<Profile>('/profile');
  },
  uploadProfileFile(file: File) {
    const form = new FormData();
    form.append('file', file);
    return request<Profile>('/profile/upload', { method: 'POST', body: form });
  },
  uploadProfileText(resume_text: string, filename = 'pasted_resume.txt') {
    return request<Profile>('/profile/text', {
      method: 'POST',
      body: JSON.stringify({ resume_text, filename }),
    });
  },
  updateProfile(payload: {
    skills?: string[];
    years_experience?: number | null;
    level_override?: ExperienceLevel | null;
    preferred_region?: RegionPreference;
    education?: string[];
    work_experience?: string[];
    internships?: string[];
    projects?: string[];
    summary?: string;
  }) {
    return request<Profile>('/profile', {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  // Analysis
  runAnalysis(payload: { resume_text?: string; jd_text?: string; job_id?: number }) {
    return request<AnalysisResponse>('/analysis', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },
  uploadJdFile(file: File) {
    const form = new FormData();
    form.append('file', file);
    return request<{ filename: string; text: string }>('/analysis/upload-jd', {
      method: 'POST',
      body: form,
    });
  },
  listAnalyses() {
    return request<AnalysisSummary[]>('/analysis');
  },
  getAnalysis(id: number) {
    return request<AnalysisResponse>(`/analysis/${id}`);
  },

  // Jobs
  getJobMatches(params: Record<string, string | number | boolean | undefined>) {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== null) {
        qs.set(k, String(v));
      }
    });
    return request<JobMatchesResponse>(`/jobs/matches?${qs.toString()}`);
  },
  getJob(id: number) {
    return request<JobItem>(`/jobs/${id}`);
  },
  importJobsWorkbook(file: File) {
    const form = new FormData();
    form.append('file', file);
    return request<ImportSummary>('/jobs/import', { method: 'POST', body: form });
  },

  // Shortlist
  listShortlist() {
    return request<ShortlistItem[]>('/shortlist');
  },
  addShortlist(job_id: number, status: ShortlistStatus = 'saved') {
    return request<ShortlistItem>('/shortlist', {
      method: 'POST',
      body: JSON.stringify({ job_id, status }),
    });
  },
  updateShortlist(shortlist_id: number, status: ShortlistStatus) {
    return request<ShortlistItem>(`/shortlist/${shortlist_id}`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    });
  },
  removeShortlist(shortlist_id: number) {
    return request<void>(`/shortlist/${shortlist_id}`, { method: 'DELETE' });
  },

  // Health
  health() {
    return request<HealthInfo>('/health');
  },

  // Interview
  startInterview(payload: { resume_text?: string; jd_text?: string; job_id?: number; mode?: 'mock' | 'oa' }) {
    return request<InterviewSessionDetail>('/interview/start', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },
  submitInterviewAnswer(
    sessionId: number,
    payload: { question_index: number; transcript: string; duration_seconds?: number | null; input_mode: 'voice' | 'text' }
  ) {
    return request<InterviewAnswerRecord>(`/interview/${sessionId}/answer`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },
  finishInterview(sessionId: number) {
    return request<InterviewSessionDetail>(`/interview/${sessionId}/finish`, {
      method: 'POST',
    });
  },
  listInterviewSessions() {
    return request<InterviewSessionSummary[]>('/interview/sessions');
  },
  getInterviewSession(sessionId: number) {
    return request<InterviewSessionDetail>(`/interview/${sessionId}`);
  },

  // OA Arena
  listOAProblems(params: { jd_text?: string; job_id?: number; topic?: string; difficulty?: string; language?: string } = {}) {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '') qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<OAProblemSummary[]>(`/oa/problems${suffix}`);
  },
  getOAProblem(slug: string) {
    return request<OAProblemDetail>(`/oa/problems/${slug}`);
  },
  runOACode(slug: string, code: string) {
    return request<OARunResponse>('/oa/run', {
      method: 'POST',
      body: JSON.stringify({ slug, code }),
    });
  },
  submitOACode(slug: string, code: string) {
    return request<OARunResponse>('/oa/submit', {
      method: 'POST',
      body: JSON.stringify({ slug, code }),
    });
  },
  listOASubmissions() {
    return request<OASubmissionSummary[]>('/oa/submissions');
  },

  // Roadmaps
  listRoadmapDepartments() {
    return request<RoadmapDepartment[]>('/roadmaps/departments');
  },
  listRoadmapPlans() {
    return request<RoadmapPlanSummary[]>('/roadmaps/plans');
  },
  createCareerRoadmap(department: string, days: number) {
    return request<RoadmapPlanDetail>('/roadmaps/career', {
      method: 'POST',
      body: JSON.stringify({ department, days }),
    });
  },
  createCountdownRoadmap(payload: { days: number; job_id?: number; jd_text?: string }) {
    return request<RoadmapPlanDetail>('/roadmaps/countdown', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },
  getRoadmapPlan(planId: number) {
    return request<RoadmapPlanDetail>(`/roadmaps/${planId}`);
  },
  updateRoadmapProgress(planId: number, progress: Record<string, boolean>) {
    return request<RoadmapPlanDetail>(`/roadmaps/${planId}/progress`, {
      method: 'PATCH',
      body: JSON.stringify({ progress }),
    });
  },

  // Progress & Privacy
  getProgressSummary() {
    return request<ProgressSummary>('/progress/summary');
  },
  deleteMyData() {
    return request<{ deleted: boolean; message: string }>('/profile/me', {
      method: 'DELETE',
    });
  },
};
