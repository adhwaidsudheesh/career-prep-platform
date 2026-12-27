import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { CalendarClock, CheckSquare, Compass, ExternalLink, History, Square } from 'lucide-react';
import { api } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import type {
  RoadmapDepartment,
  RoadmapPlanDetail,
  RoadmapPlanSummary,
  ShortlistItem,
} from '../../lib/types';

type Tab = 'career' | 'countdown' | 'saved';
const DURATION_OPTIONS = [30, 60, 90, 150, 365];

export function RoadmapsPage() {
  const { profile } = useAuth();
  const [searchParams] = useSearchParams();
  const initialTab = searchParams.get('mode') === 'countdown' ? 'countdown' : 'career';

  const [tab, setTab] = useState<Tab>(initialTab);
  const [departments, setDepartments] = useState<RoadmapDepartment[]>([]);
  const [selectedDept, setSelectedDept] = useState('');
  const [careerDays, setCareerDays] = useState(90);

  const [shortlist, setShortlist] = useState<ShortlistItem[]>([]);
  const [countdownDays, setCountdownDays] = useState(14);
  const [countdownJobId, setCountdownJobId] = useState('');
  const [countdownJd, setCountdownJd] = useState('');

  const [savedPlans, setSavedPlans] = useState<RoadmapPlanSummary[]>([]);
  const [activePlan, setActivePlan] = useState<RoadmapPlanDetail | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.listRoadmapDepartments().then((list) => {
      setDepartments(list);
      const topField = profile?.fields?.[0]?.department;
      if (topField && list.some((d) => d.department === topField)) {
        setSelectedDept(topField);
      } else if (list.length > 0) {
        setSelectedDept(list[0].department);
      }
    }).catch(() => {});
    api.listShortlist().then(setShortlist).catch(() => {});
    api.listRoadmapPlans().then(setSavedPlans).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const planIdParam = searchParams.get('plan');
    if (planIdParam) {
      const id = Number(planIdParam);
      if (!Number.isNaN(id)) {
        api.getRoadmapPlan(id).then((d) => {
          setActivePlan(d);
          setTab(d.kind === 'countdown' ? 'countdown' : 'career');
        }).catch(() => {});
      }
    }
  }, [searchParams]);

  async function refreshSaved() {
    api.listRoadmapPlans().then(setSavedPlans).catch(() => {});
  }

  async function handleBuildCareer() {
    setError(null);
    setBusy(true);
    try {
      const plan = await api.createCareerRoadmap(selectedDept, careerDays);
      setActivePlan(plan);
      await refreshSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not build career roadmap.');
    } finally {
      setBusy(false);
    }
  }

  async function handleBuildCountdown() {
    setError(null);
    setBusy(true);
    try {
      const jobIdNum = countdownJobId ? Number(countdownJobId) : undefined;
      const plan = await api.createCountdownRoadmap({
        days: countdownDays,
        job_id: jobIdNum && !Number.isNaN(jobIdNum) ? jobIdNum : undefined,
        jd_text: countdownJd.trim() || undefined,
      });
      setActivePlan(plan);
      await refreshSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not build countdown plan.');
    } finally {
      setBusy(false);
    }
  }

  async function toggleTick(itemId: string) {
    if (!activePlan) return;
    const nextVal = !activePlan.progress[itemId];
    const optimistic = { ...activePlan.progress, [itemId]: nextVal };
    setActivePlan({ ...activePlan, progress: optimistic });
    try {
      const updated = await api.updateRoadmapProgress(activePlan.id, { [itemId]: nextVal });
      setActivePlan(updated);
      await refreshSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save progress.');
    }
  }

  async function openPlan(id: number) {
    setError(null);
    try {
      const plan = await api.getRoadmapPlan(id);
      setActivePlan(plan);
      setTab(plan.kind === 'countdown' ? 'countdown' : 'career');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not open plan.');
    }
  }

  return (
    <div className="space-y-6">
      <header className="border-b border-[var(--rule)] pb-4 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-wider text-[var(--ink-muted)] font-medium">
            Portal 4
          </p>
          <h1 className="text-2xl font-semibold text-[var(--ink)] mt-0.5">Roadmaps</h1>
          <p className="text-sm text-[var(--ink-muted)] mt-1">
            Market-backed department career paths and day-by-day interview countdown plans.
          </p>
        </div>

        <div className="flex items-center gap-1 bg-white border border-[var(--rule)] rounded p-1">
          {[
            { id: 'career', label: 'Career Path', icon: Compass },
            { id: 'countdown', label: 'Interview Countdown', icon: CalendarClock },
            { id: 'saved', label: `Saved (${savedPlans.length})`, icon: History },
          ].map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id as Tab)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded text-sm font-medium ${
                tab === id
                  ? 'bg-[var(--blue-wash)] text-[var(--blue-ink)]'
                  : 'text-[var(--ink-muted)] hover:text-[var(--ink)]'
              }`}
            >
              <Icon size={14} /> {label}
            </button>
          ))}
        </div>
      </header>

      {error && (
        <div className="rounded border border-[#e3b2b2] bg-[var(--err-wash)] px-4 py-3 text-sm text-[var(--err-ink)]">
          {error}
        </div>
      )}

      {tab === 'career' && (
        <section className="panel p-5 space-y-4">
          <div className="grid gap-3 md:grid-cols-[1fr_180px_auto] items-end">
            <div>
              <label htmlFor="dept-select" className="block text-xs font-medium text-[var(--ink-muted)] mb-1">
                Department
              </label>
              <select
                id="dept-select"
                className="field-input"
                value={selectedDept}
                onChange={(e) => setSelectedDept(e.target.value)}
              >
                {departments.map((d) => (
                  <option key={d.department} value={d.department}>
                    {d.department} ({d.job_count} jobs{d.curated ? ' · full guide' : ''})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="career-days" className="block text-xs font-medium text-[var(--ink-muted)] mb-1">
                Duration view
              </label>
              <select
                id="career-days"
                className="field-input"
                value={careerDays}
                onChange={(e) => setCareerDays(Number(e.target.value))}
              >
                {DURATION_OPTIONS.map((d) => (
                  <option key={d} value={d}>
                    {d} days
                  </option>
                ))}
              </select>
            </div>
            <button
              type="button"
              disabled={busy || !selectedDept}
              onClick={handleBuildCareer}
              className="btn-primary px-4 py-2 text-sm"
            >
              {busy ? 'Generating...' : 'Generate roadmap'}
            </button>
          </div>
          <p className="margin-note text-[18px]">
            Defaults to your top profile department and combines workbook skill percentages with prerequisite ordering.
          </p>
        </section>
      )}

      {tab === 'countdown' && (
        <section className="panel p-5 space-y-4">
          <div className="grid gap-3 md:grid-cols-[160px_1fr]">
            <div>
              <label htmlFor="cd-days" className="block text-xs font-medium text-[var(--ink-muted)] mb-1">
                Days until interview (1–60)
              </label>
              <input
                id="cd-days"
                type="number"
                min={1}
                max={60}
                className="field-input"
                value={countdownDays}
                onChange={(e) => setCountdownDays(Math.max(1, Math.min(60, Number(e.target.value) || 1)))}
              />
            </div>
            <div>
              <label htmlFor="cd-job" className="block text-xs font-medium text-[var(--ink-muted)] mb-1">
                Shortlisted job (optional)
              </label>
              <select
                id="cd-job"
                className="field-input"
                value={countdownJobId}
                onChange={(e) => {
                  const val = e.target.value;
                  setCountdownJobId(val);
                  const found = shortlist.find((s) => String(s.job_id) === val);
                  if (found) setCountdownJd(found.job.synthetic_jd);
                }}
              >
                <option value="">Paste a custom job description</option>
                {shortlist.map((s) => (
                  <option key={s.id} value={String(s.job_id)}>
                    {s.job.title} — {s.job.company}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <textarea
            rows={4}
            className="field-input"
            placeholder="Paste the target job description here..."
            value={countdownJd}
            onChange={(e) => setCountdownJd(e.target.value)}
          />

          <div className="flex justify-end">
            <button
              type="button"
              disabled={busy || (!countdownJd.trim() && !countdownJobId)}
              onClick={handleBuildCountdown}
              className="btn-primary px-4 py-2 text-sm"
            >
              {busy ? 'Planning...' : `Build ${countdownDays}-day countdown`}
            </button>
          </div>
        </section>
      )}

      {tab === 'saved' && (
        <section className="panel p-5">
          <h2 className="text-base font-semibold text-[var(--ink)] mb-3">Saved roadmap plans</h2>
          {savedPlans.length === 0 ? (
            <p className="margin-note text-[20px]">
              No saved plans yet. Generate a Career Path or Interview Countdown above.
            </p>
          ) : (
            <div className="divide-y divide-[var(--rule)]">
              {savedPlans.map((p) => (
                <div key={p.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="text-sm font-medium text-[var(--ink)]">
                      {p.title}{' '}
                      <span className="text-xs text-[var(--ink-muted)] font-normal">
                        ({p.kind === 'career' ? 'Career Path' : 'Countdown'} · {p.days} days)
                      </span>
                    </p>
                    <p className="text-xs text-[var(--ink-muted)]">
                      {p.done_items}/{p.total_items} ticked · {p.progress_pct}% complete
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => openPlan(p.id)}
                    className="btn-secondary px-3 py-1 text-xs"
                  >
                    Open
                  </button>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {/* Active Career Path detail */}
      {tab === 'career' && activePlan && activePlan.kind === 'career' && (
        <div className="space-y-5">
          <section className="panel p-5 space-y-3">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="text-lg font-semibold text-[var(--ink)]">
                  {activePlan.plan.department} — {activePlan.days}-day plan
                </h2>
                <p className="text-xs text-[var(--ink-muted)] mt-0.5">
                  {activePlan.plan.summary}
                </p>
                <p className="text-[11px] text-[var(--ink-muted)] mt-1">
                  Source: {activePlan.plan.source_mode} · {activePlan.plan.total_department_jobs} active jobs analyzed
                </p>
              </div>
              <div className="border border-[var(--blue-ink)] bg-[var(--blue-wash)] rounded px-4 py-2 text-center">
                <p className="text-xl font-semibold text-[var(--blue-ink)] tabular-nums">
                  {activePlan.progress_pct}%
                </p>
                <p className="text-[10px] text-[var(--ink-muted)]">
                  {activePlan.done_items}/{activePlan.total_items} done
                </p>
              </div>
            </div>
            <div className="h-2 bg-[#e8eef7] rounded-sm overflow-hidden">
              <div className="h-full bg-[var(--blue-ink)] transition-all" style={{ width: `${activePlan.progress_pct}%` }} />
            </div>
          </section>

          {/* Market skills from workbook */}
          {activePlan.plan.market_skills?.length > 0 && (
            <section className="panel p-5 space-y-3">
              <h3 className="text-sm font-semibold text-[var(--ink)]">
                Top requested skills in {activePlan.plan.department} (real workbook data)
              </h3>
              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                {activePlan.plan.market_skills.slice(0, 18).map((m: any) => (
                  <div key={m.skill} className="panel-subtle px-3 py-2 text-xs space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-[var(--ink)]">{m.skill}</span>
                      <span
                        className={`text-[10px] px-1.5 py-0.5 rounded border ${
                          m.has_skill
                            ? 'bg-[var(--ok-wash)] text-[var(--ok-ink)] border-[#b4dcc5]'
                            : 'bg-[var(--err-wash)] text-[var(--err-ink)] border-[#edd0d0]'
                        }`}
                      >
                        {m.has_skill ? 'Have' : 'Gap'}
                      </span>
                    </div>
                    <div className="h-1.5 bg-[#e8eef7] rounded-sm overflow-hidden">
                      <div className="h-full bg-[var(--blue-ink)]" style={{ width: `${Math.min(100, m.pct)}%` }} />
                    </div>
                    <p className="text-[11px] text-[var(--ink-muted)]">
                      asked in {m.pct}% of {activePlan.plan.department} jobs ({m.count}/{m.total_jobs})
                    </p>
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Staged checklist */}
          {(activePlan.plan.stages || []).map((stage: any) => (
            <section key={stage.name} className="panel p-5 space-y-3">
              <div className="border-b border-[var(--rule)] pb-2 flex flex-wrap items-baseline justify-between gap-2">
                <div>
                  <h3 className="text-base font-semibold text-[var(--ink)]">{stage.name}</h3>
                  <p className="text-xs text-[var(--ink-muted)]">{stage.focus}</p>
                </div>
                {stage.docs?.length > 0 && (
                  <div className="flex flex-wrap gap-2">
                    {stage.docs.map((doc: any) => (
                      <a
                        key={doc.url}
                        href={doc.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-xs text-[var(--blue-ink)] hover:underline inline-flex items-center gap-1"
                      >
                        {doc.label} <ExternalLink size={11} />
                      </a>
                    ))}
                  </div>
                )}
              </div>

              <div className="space-y-2">
                {(stage.items || []).map((item: any) => {
                  const checked = Boolean(activePlan.progress[item.id]);
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => toggleTick(item.id)}
                      className={`w-full text-left rounded border px-3 py-2.5 flex items-start gap-2.5 transition-colors ${
                        checked
                          ? 'bg-[var(--ok-wash)] border-[#b4dcc5]'
                          : 'bg-white border-[var(--rule)] hover:border-[var(--rule-strong)]'
                      }`}
                    >
                      {checked ? (
                        <CheckSquare size={16} className="text-[var(--ok-ink)] shrink-0 mt-0.5" />
                      ) : (
                        <Square size={16} className="text-[var(--ink-muted)] shrink-0 mt-0.5" />
                      )}
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className={`text-sm font-medium ${checked ? 'line-through text-[var(--ok-ink)]' : 'text-[var(--ink)]'}`}>
                            {item.title}
                          </span>
                          <span className="text-[11px] text-[var(--ink-muted)]">
                            {item.day_range}
                            {item.pct_jobs !== null && item.pct_jobs !== undefined ? ` · ${item.pct_jobs}% of jobs` : ''}
                          </span>
                        </div>
                        <p className="text-xs text-[var(--ink-muted)] mt-0.5">{item.recommendation}</p>
                        {item.has_skill && (
                          <span className="inline-block mt-1 text-[10px] px-1.5 py-0.5 rounded bg-[var(--ok-wash)] border border-[#b4dcc5] text-[var(--ok-ink)]">
                            Already on your resume
                          </span>
                        )}
                      </div>
                    </button>
                  );
                })}
              </div>
            </section>
          ))}
        </div>
      )}

      {/* Active Countdown detail */}
      {tab === 'countdown' && activePlan && activePlan.kind === 'countdown' && (
        <div className="space-y-4">
          <section className="panel p-5 space-y-2">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="text-lg font-semibold text-[var(--ink)]">
                  {activePlan.days}-day countdown: {activePlan.plan.target_title}
                </h2>
                <p className="text-xs text-[var(--ink-muted)] mt-0.5">{activePlan.plan.strategy}</p>
              </div>
              <span className="text-sm font-semibold text-[var(--blue-ink)] tabular-nums">
                {activePlan.done_items}/{activePlan.total_items} days done ({activePlan.progress_pct}%)
              </span>
            </div>
            <div className="h-2 bg-[#e8eef7] rounded-sm overflow-hidden">
              <div className="h-full bg-[var(--blue-ink)]" style={{ width: `${activePlan.progress_pct}%` }} />
            </div>
          </section>

          <div className="space-y-2.5">
            {(activePlan.plan.days_plan || []).map((day: any) => {
              const checked = Boolean(activePlan.progress[day.id]);
              return (
                <div
                  key={day.id}
                  className={`panel p-4 flex items-start gap-3 ${
                    checked ? 'bg-[var(--ok-wash)] border-[#b4dcc5]' : day.is_final_day ? 'bg-[var(--blue-wash)] border-[var(--blue-ink)]/40' : ''
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => toggleTick(day.id)}
                    aria-label={`Mark day ${day.day} complete`}
                    className="mt-0.5 shrink-0"
                  >
                    {checked ? (
                      <CheckSquare size={18} className="text-[var(--ok-ink)]" />
                    ) : (
                      <Square size={18} className="text-[var(--ink-muted)]" />
                    )}
                  </button>
                  <div className="min-w-0 flex-1 space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-xs font-semibold text-[var(--blue-ink)]">Day {day.day}</span>
                      <span className="text-sm font-semibold text-[var(--ink)]">{day.title}</span>
                    </div>
                    <p className="text-xs text-[var(--ink-muted)]">
                      Topics: {(day.topics || []).join(' · ')}
                    </p>
                    <ul className="space-y-1 text-xs text-[var(--ink)]">
                      {(day.tasks || []).map((t: any, i: number) => (
                        <li key={i} className="flex flex-wrap items-center gap-2">
                          <span>• {t.label}</span>
                          {t.to && (
                            <Link to={t.to} className="text-[var(--blue-ink)] hover:underline">
                              Open →
                            </Link>
                          )}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
