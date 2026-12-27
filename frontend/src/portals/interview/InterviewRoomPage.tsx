import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Code2, History, Mic, ShieldAlert } from 'lucide-react';
import { api } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import type {
  InterviewSessionDetail,
  InterviewSessionSummary,
  OASubmissionSummary,
  ShortlistItem,
} from '../../lib/types';
import { MockInterviewView } from './MockInterviewView';
import { OAArenaView } from './OAArenaView';

type Mode = 'setup' | 'mock' | 'oa' | 'history';

export function InterviewRoomPage() {
  const { profile } = useAuth();
  const [mode, setMode] = useState<Mode>('setup');
  const [runnerEnabled, setRunnerEnabled] = useState<boolean | null>(null);
  const [shortlist, setShortlist] = useState<ShortlistItem[]>([]);
  const [selectedJobId, setSelectedJobId] = useState('');
  const [jdText, setJdText] = useState('');
  const [activeSession, setActiveSession] = useState<InterviewSessionDetail | null>(null);

  const [sessions, setSessions] = useState<InterviewSessionSummary[]>([]);
  const [submissions, setSubmissions] = useState<OASubmissionSummary[]>([]);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.health().then((h) => setRunnerEnabled(h.enable_code_runner)).catch(() => setRunnerEnabled(false));
    api.listShortlist().then(setShortlist).catch(() => {});
  }, []);

  useEffect(() => {
    if (mode === 'history') {
      api.listInterviewSessions().then(setSessions).catch(() => {});
      api.listOASubmissions().then(setSubmissions).catch(() => {});
    }
  }, [mode]);

  async function handleStartMock() {
    setError(null);
    setStarting(true);
    try {
      const jobIdNum = selectedJobId ? Number(selectedJobId) : undefined;
      const session = await api.startInterview({
        jd_text: jdText.trim() || undefined,
        job_id: jobIdNum && !Number.isNaN(jobIdNum) ? jobIdNum : undefined,
        mode: 'mock',
      });
      setActiveSession(session);
      setMode('mock');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not start mock interview.');
    } finally {
      setStarting(false);
    }
  }

  async function openPastSession(id: number) {
    setError(null);
    try {
      const session = await api.getInterviewSession(id);
      setActiveSession(session);
      setMode('mock');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load session.');
    }
  }

  return (
    <div className="space-y-6">
      <header className="border-b border-[var(--rule)] pb-4 flex flex-wrap items-end justify-between gap-4 no-print">
        <div>
          <p className="text-xs uppercase tracking-wider text-[var(--ink-muted)] font-medium">
            Portal 3
          </p>
          <h1 className="text-2xl font-semibold text-[var(--ink)] mt-0.5">Interview Room</h1>
          <p className="text-sm text-[var(--ink-muted)] mt-1">
            Practice only — run a 10-question Mock Interview or solve original OA Arena problems.
          </p>
        </div>

        <div className="flex items-center gap-1 bg-white border border-[var(--rule)] rounded p-1">
          <button
            type="button"
            onClick={() => setMode('setup')}
            className={`px-3 py-1.5 rounded text-sm font-medium ${
              mode === 'setup'
                ? 'bg-[var(--blue-wash)] text-[var(--blue-ink)]'
                : 'text-[var(--ink-muted)] hover:text-[var(--ink)]'
            }`}
          >
            Setup
          </button>
          <button
            type="button"
            onClick={() => setMode('history')}
            className={`px-3 py-1.5 rounded text-sm font-medium inline-flex items-center gap-1.5 ${
              mode === 'history'
                ? 'bg-[var(--blue-wash)] text-[var(--blue-ink)]'
                : 'text-[var(--ink-muted)] hover:text-[var(--ink)]'
            }`}
          >
            <History size={14} /> History
          </button>
        </div>
      </header>

      {error && (
        <div className="rounded border border-[#e3b2b2] bg-[var(--err-wash)] px-4 py-3 text-sm text-[var(--err-ink)] no-print">
          {error}
        </div>
      )}

      {mode === 'setup' && (
        <div className="space-y-5">
          {!profile?.has_profile && (
            <div className="panel p-4 flex flex-wrap items-center justify-between gap-3 border-l-4 border-l-[var(--blue-ink)]">
              <p className="text-sm text-[var(--ink)]">
                Upload your resume in Resume Lab first so Mock Interview can ask project and skill-gap questions.
              </p>
              <Link to="/resume" className="btn-primary px-3.5 py-1.5 text-xs">
                Go to Resume Lab
              </Link>
            </div>
          )}

          <section className="panel p-5 md:p-6 space-y-4">
            <div>
              <h2 className="text-base font-semibold text-[var(--ink)]">
                1. Choose target job description
              </h2>
              <p className="text-xs text-[var(--ink-muted)] mt-0.5">
                Pick a shortlisted role or paste a JD. Used for both interview questions and OA recommendations.
              </p>
            </div>

            {shortlist.length > 0 && (
              <select
                aria-label="Shortlisted job"
                className="field-input max-w-xl"
                value={selectedJobId}
                onChange={(e) => {
                  const val = e.target.value;
                  setSelectedJobId(val);
                  const found = shortlist.find((s) => String(s.job_id) === val);
                  if (found) setJdText(found.job.synthetic_jd);
                }}
              >
                <option value="">Paste a custom job description</option>
                {shortlist.map((s) => (
                  <option key={s.id} value={String(s.job_id)}>
                    {s.job.title} — {s.job.company}
                  </option>
                ))}
              </select>
            )}

            <textarea
              rows={6}
              className="field-input"
              placeholder="Paste the JD here (e.g. Data Engineer requiring Python, SQL, Airflow, Docker, AWS)..."
              value={jdText}
              onChange={(e) => setJdText(e.target.value)}
            />
          </section>

          <section className="grid gap-4 md:grid-cols-2">
            <div className="panel p-5 space-y-3 flex flex-col justify-between">
              <div className="space-y-2">
                <div className="flex items-center gap-2 text-[var(--blue-ink)]">
                  <Mic size={18} />
                  <h2 className="text-base font-semibold text-[var(--ink)]">Mock Interview</h2>
                </div>
                <p className="text-xs text-[var(--ink-muted)] leading-relaxed">
                  10 mixed questions (technical, resume projects, skill gaps, behavioral, role-specific).
                  Read aloud with browser speech synthesis; answer by Chrome voice or text. Optional local-only camera preview.
                </p>
              </div>
              <button
                type="button"
                disabled={starting || !profile?.has_profile || (!jdText.trim() && !selectedJobId)}
                onClick={handleStartMock}
                className="btn-primary w-full py-2.5 text-sm"
              >
                {starting ? 'Preparing 10 questions...' : 'Start Mock Interview'}
              </button>
            </div>

            {runnerEnabled ? (
              <div className="panel p-5 space-y-3 flex flex-col justify-between">
                <div className="space-y-2">
                  <div className="flex items-center gap-2 text-[var(--blue-ink)]">
                    <Code2 size={18} />
                    <h2 className="text-base font-semibold text-[var(--ink)]">OA Arena</h2>
                  </div>
                  <p className="text-xs text-[var(--ink-muted)] leading-relaxed">
                    15 original coding practice problems (12 Python DSA + 3 SQLite SQL), recommended from your JD skills.
                    Includes CodeMirror 6 editor, sample runs, hidden tests, and 3-second timeout protection.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setMode('oa')}
                  className="btn-secondary w-full py-2.5 text-sm"
                >
                  Open OA Arena
                </button>
              </div>
            ) : (
              <div className="panel-subtle p-5 space-y-2">
                <div className="flex items-center gap-2 text-[var(--warn-ink)]">
                  <ShieldAlert size={17} />
                  <h2 className="text-sm font-semibold">OA Arena disabled</h2>
                </div>
                <p className="text-xs text-[var(--ink-muted)] leading-relaxed">
                  Code execution is turned off (`ENABLE_CODE_RUNNER=false`) for safety on public hosting.
                  For local laptop practice, set <code className="font-mono">ENABLE_CODE_RUNNER=true</code> in <code className="font-mono">.env</code> and restart the backend.
                </p>
              </div>
            )}
          </section>
        </div>
      )}

      {mode === 'mock' && activeSession && (
        <MockInterviewView
          session={activeSession}
          onUpdate={setActiveSession}
          onBack={() => setMode('setup')}
        />
      )}

      {mode === 'oa' && runnerEnabled && (
        <OAArenaView
          jdText={jdText.trim() || undefined}
          jobId={selectedJobId ? Number(selectedJobId) : undefined}
          onBack={() => setMode('setup')}
        />
      )}

      {mode === 'history' && (
        <div className="space-y-5">
          <section className="panel p-5">
            <h2 className="text-base font-semibold text-[var(--ink)] mb-3">
              Mock interview sessions ({sessions.length})
            </h2>
            {sessions.length === 0 ? (
              <p className="margin-note text-[20px]">No mock interviews yet.</p>
            ) : (
              <div className="divide-y divide-[var(--rule)]">
                {sessions.map((s) => (
                  <div key={s.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="text-sm font-medium text-[var(--ink)]">{s.jd_preview}</p>
                      <p className="text-xs text-[var(--ink-muted)]">
                        {s.answered_count}/{s.question_count} answered · {new Date(s.created_at).toLocaleString()}
                      </p>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="text-sm font-semibold text-[var(--blue-ink)] tabular-nums">
                        {s.overall_score !== null ? `${Math.round(s.overall_score)}/100` : 'In progress'}
                      </span>
                      <button
                        type="button"
                        onClick={() => openPastSession(s.id)}
                        className="btn-secondary px-3 py-1 text-xs"
                      >
                        {s.overall_score !== null ? 'View report' : 'Resume'}
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="panel p-5">
            <h2 className="text-base font-semibold text-[var(--ink)] mb-3">
              OA Arena submissions ({submissions.length})
            </h2>
            {submissions.length === 0 ? (
              <p className="margin-note text-[20px]">No code submissions yet.</p>
            ) : (
              <div className="divide-y divide-[var(--rule)]">
                {submissions.map((sub) => (
                  <div key={sub.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div>
                      <span className="font-medium text-[var(--ink)]">{sub.problem_title}</span>
                      <span className="text-[var(--ink-muted)] ml-2 capitalize">({sub.difficulty})</span>
                    </div>
                    <div className="flex items-center gap-3 tabular-nums">
                      <span className={sub.passed === sub.total ? 'text-[var(--ok-ink)] font-semibold' : 'text-[var(--err-ink)]'}>
                        {sub.passed}/{sub.total} passed
                      </span>
                      <span className="text-[var(--ink-muted)]">{sub.runtime_ms.toFixed(1)} ms</span>
                      <span className="text-[var(--ink-muted)]">{new Date(sub.created_at).toLocaleDateString()}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
