import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Trash2 } from 'lucide-react';
import { api } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import type { ProgressSummary } from '../../lib/types';

export function MyProgressPage() {
  const { logout } = useAuth();
  const navigate = useNavigate();
  const [summary, setSummary] = useState<ProgressSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getProgressSummary()
      .then(setSummary)
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not load progress.'))
      .finally(() => setLoading(false));
  }, []);

  async function handleDeleteAll() {
    setDeleting(true);
    setError(null);
    try {
      await api.deleteMyData();
      logout();
      navigate('/login');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete account data.');
      setDeleting(false);
    }
  }

  return (
    <div className="space-y-6">
      <header className="border-b border-[var(--rule)] pb-4">
        <p className="text-xs uppercase tracking-wider text-[var(--ink-muted)] font-medium">
          Portal 5
        </p>
        <h1 className="text-2xl font-semibold text-[var(--ink)] mt-0.5">My Progress</h1>
        <p className="text-sm text-[var(--ink-muted)] mt-1">
          A single page summarizing everything you have done across all five portals.
        </p>
      </header>

      {error && (
        <div className="rounded border border-[#e3b2b2] bg-[var(--err-wash)] px-4 py-3 text-sm text-[var(--err-ink)]">
          {error}
        </div>
      )}

      {loading || !summary ? (
        <div className="panel p-8 text-center text-sm text-[var(--ink-muted)]">
          Loading progress summary...
        </div>
      ) : (
        <>
          {/* Top KPI strip */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="panel p-4">
              <p className="text-xs text-[var(--ink-muted)]">Profile completeness</p>
              <p className="text-2xl font-semibold text-[var(--ink)] mt-1 tabular-nums">
                {summary.profile.completeness}%
              </p>
              <p className="text-[11px] text-[var(--ink-muted)] mt-0.5 capitalize">
                {summary.profile.skills_count} skills · {summary.profile.effective_level}
              </p>
            </div>
            <div className="panel p-4">
              <p className="text-xs text-[var(--ink-muted)]">Shortlisted jobs</p>
              <p className="text-2xl font-semibold text-[var(--ink)] mt-1 tabular-nums">
                {summary.shortlist.total}
              </p>
              <p className="text-[11px] text-[var(--ink-muted)] mt-0.5">
                {summary.shortlist.by_status.applied || 0} applied · {summary.shortlist.by_status.interviewing || 0} interviewing
              </p>
            </div>
            <div className="panel p-4">
              <p className="text-xs text-[var(--ink-muted)]">Mock interviews</p>
              <p className="text-2xl font-semibold text-[var(--ink)] mt-1 tabular-nums">
                {summary.interviews.completed_sessions}
              </p>
              <p className="text-[11px] text-[var(--ink-muted)] mt-0.5">
                {summary.interviews.total_sessions} total started
              </p>
            </div>
            <div className="panel p-4">
              <p className="text-xs text-[var(--ink-muted)]">OA problems solved</p>
              <p className="text-2xl font-semibold text-[var(--ink)] mt-1 tabular-nums">
                {summary.oa.unique_solved} / {summary.oa.total_problems}
              </p>
              <p className="text-[11px] text-[var(--ink-muted)] mt-0.5">
                {summary.oa.total_submissions} total submissions
              </p>
            </div>
          </div>

          {/* Shortlist breakdown & Interview trend chart */}
          <div className="grid gap-5 lg:grid-cols-2">
            <section className="panel p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-[var(--ink)]">Shortlist by status</h2>
                <Link to="/jobs" className="text-xs text-[var(--blue-ink)] hover:underline">
                  Open Job Board →
                </Link>
              </div>
              <div className="space-y-2">
                {Object.entries(summary.shortlist.by_status).map(([st, cnt]) => {
                  const pct = summary.shortlist.total ? Math.round((cnt / summary.shortlist.total) * 100) : 0;
                  return (
                    <div key={st}>
                      <div className="flex justify-between text-xs mb-1">
                        <span className="capitalize text-[var(--ink-muted)]">{st}</span>
                        <span className="font-medium tabular-nums text-[var(--ink)]">{cnt}</span>
                      </div>
                      <div className="h-2 bg-[#e8eef7] rounded-sm overflow-hidden">
                        <div className="h-full bg-[var(--blue-ink)]" style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>

            <section className="panel p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-[var(--ink)]">Interview score trend</h2>
                <Link to="/interview" className="text-xs text-[var(--blue-ink)] hover:underline">
                  Start session →
                </Link>
              </div>
              {summary.interviews.trend.length === 0 ? (
                <p className="margin-note text-[20px]">
                  Complete a mock interview to see your score trend line here.
                </p>
              ) : (
                <TrendLineChart points={summary.interviews.trend} />
              )}
            </section>
          </div>

          {/* OA by topic & Analyses */}
          <div className="grid gap-5 lg:grid-cols-2">
            <section className="panel p-5 space-y-3">
              <h2 className="text-sm font-semibold text-[var(--ink)]">OA solved by topic</h2>
              {summary.oa.solved_by_topic.length === 0 ? (
                <p className="margin-note text-[20px]">
                  Solve your first OA Arena problem to track topic mastery.
                </p>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {summary.oa.solved_by_topic.map((t) => (
                    <span
                      key={t.topic}
                      className="rounded border border-[#b4dcc5] bg-[var(--ok-wash)] px-2.5 py-1 text-xs font-medium text-[var(--ok-ink)]"
                    >
                      {t.topic}: {t.count}
                    </span>
                  ))}
                </div>
              )}
            </section>

            <section className="panel p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-[var(--ink)]">
                  Resume analyses ({summary.analyses.count})
                </h2>
                <Link to="/resume" className="text-xs text-[var(--blue-ink)] hover:underline">
                  Resume Lab →
                </Link>
              </div>
              {summary.analyses.recent.length === 0 ? (
                <p className="margin-note text-[20px]">No Resume Lab analyses yet.</p>
              ) : (
                <div className="divide-y divide-[var(--rule)] text-xs">
                  {summary.analyses.recent.map((a) => (
                    <div key={a.id} className="py-2 flex items-center justify-between gap-2">
                      <span className="text-[var(--ink)] truncate">
                        {a.jd_title || 'Job analysis'}
                      </span>
                      <span className="font-semibold text-[var(--blue-ink)] tabular-nums shrink-0">
                        {a.score}/100
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>

          {/* Roadmaps progress */}
          <section className="panel p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-[var(--ink)]">
                Roadmap progress ({summary.roadmaps.length})
              </h2>
              <Link to="/roadmaps" className="text-xs text-[var(--blue-ink)] hover:underline">
                Open Roadmaps →
              </Link>
            </div>
            {summary.roadmaps.length === 0 ? (
              <p className="margin-note text-[20px]">No roadmap plans created yet.</p>
            ) : (
              <div className="space-y-3">
                {summary.roadmaps.map((rm) => (
                  <div key={rm.id} className="space-y-1">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <Link
                        to={`/roadmaps?plan=${rm.id}`}
                        className="font-medium text-[var(--ink)] hover:text-[var(--blue-ink)] hover:underline"
                      >
                        {rm.title} ({rm.kind === 'career' ? 'Career Path' : 'Countdown'} · {rm.days}d)
                      </Link>
                      <span className="tabular-nums text-[var(--ink-muted)]">
                        {rm.done_items}/{rm.total_items} ({rm.progress_pct}%)
                      </span>
                    </div>
                    <div className="h-2 bg-[#e8eef7] rounded-sm overflow-hidden">
                      <div className="h-full bg-[var(--blue-ink)]" style={{ width: `${rm.progress_pct}%` }} />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Privacy: Delete my data */}
          <section className="panel p-5 border-[#e3b2b2] bg-[#fffafa] space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-sm font-semibold text-[var(--err-ink)]">Privacy &amp; data</h2>
                <p className="text-xs text-[var(--ink-muted)] mt-0.5">
                  Permanently delete your account, resume profile, shortlist, analyses, interview sessions, OA submissions, and roadmaps.
                </p>
              </div>
              {!confirmDelete ? (
                <button
                  type="button"
                  onClick={() => setConfirmDelete(true)}
                  className="btn-secondary px-3 py-1.5 text-xs text-[var(--err-ink)] border-[#e3b2b2] inline-flex items-center gap-1.5"
                >
                  <Trash2 size={13} /> Delete my data
                </button>
              ) : (
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setConfirmDelete(false)}
                    className="btn-secondary px-3 py-1.5 text-xs"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    disabled={deleting}
                    onClick={handleDeleteAll}
                    className="px-3 py-1.5 rounded text-xs font-medium bg-[#b42323] text-white"
                  >
                    {deleting ? 'Deleting...' : 'Confirm permanent delete'}
                  </button>
                </div>
              )}
            </div>
          </section>
        </>
      )}
    </div>
  );
}

function TrendLineChart({ points }: { points: { id: number; date: string; score: number; label: string }[] }) {
  const width = 460;
  const height = 150;
  const pad = 24;
  const innerW = width - pad * 2;
  const innerH = height - pad * 2;

  const coords = points.map((p, i) => {
    const x = points.length === 1 ? pad + innerW / 2 : pad + (i / (points.length - 1)) * innerW;
    const y = pad + ((100 - Math.max(0, Math.min(100, p.score))) / 100) * innerH;
    return { x, y, ...p };
  });

  const pathD = coords.map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x} ${c.y}`).join(' ');

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-[155px]" role="img" aria-label="Interview score trend line chart">
      {[0, 50, 100].map((v) => {
        const y = pad + ((100 - v) / 100) * innerH;
        return (
          <g key={v}>
            <line x1={pad} y1={y} x2={width - pad} y2={y} stroke="#d5e0ee" strokeDasharray="3 3" />
            <text x={pad - 6} y={y + 4} textAnchor="end" fontSize="10" fill="#4b5d7a">
              {v}
            </text>
          </g>
        );
      })}
      {coords.length > 1 && <path d={pathD} fill="none" stroke="#1f4f8f" strokeWidth="2.5" />}
      {coords.map((c) => (
        <g key={c.id}>
          <circle cx={c.x} cy={c.y} r="4" fill="#1f4f8f" />
          <text x={c.x} y={c.y - 8} textAnchor="middle" fontSize="10" fill="#16233b">
            {Math.round(c.score)}
          </text>
        </g>
      ))}
    </svg>
  );
}
