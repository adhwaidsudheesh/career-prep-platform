import { useEffect, useState } from 'react';
import CodeMirror from '@uiw/react-codemirror';
import { python } from '@codemirror/lang-python';
import { sql } from '@codemirror/lang-sql';
import { CheckCircle2, Play, Send, XCircle } from 'lucide-react';
import { api } from '../../lib/api';
import type { OAProblemDetail, OAProblemSummary, OARunResponse } from '../../lib/types';

export function OAArenaView({
  jdText,
  jobId,
  onBack,
}: {
  jdText?: string;
  jobId?: number;
  onBack: () => void;
}) {
  const [problems, setProblems] = useState<OAProblemSummary[]>([]);
  const [selectedSlug, setSelectedSlug] = useState<string>('');
  const [detail, setDetail] = useState<OAProblemDetail | null>(null);
  const [code, setCode] = useState('');
  const [result, setResult] = useState<OARunResponse | null>(null);
  const [filterDiff, setFilterDiff] = useState('');
  const [filterLang, setFilterLang] = useState('');
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadList() {
    setLoading(true);
    try {
      const list = await api.listOAProblems({
        jd_text: jdText || undefined,
        job_id: jobId || undefined,
        difficulty: filterDiff || undefined,
        language: filterLang || undefined,
      });
      setProblems(list);
      if (list.length > 0 && !list.some((p) => p.slug === selectedSlug)) {
        setSelectedSlug(list[0].slug);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load problems.');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadList();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filterDiff, filterLang, jdText, jobId]);

  useEffect(() => {
    if (!selectedSlug) return;
    setResult(null);
    setError(null);
    api
      .getOAProblem(selectedSlug)
      .then((d) => {
        setDetail(d);
        setCode(d.starter_code);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not load problem.'));
  }, [selectedSlug]);

  async function handleRun() {
    if (!detail) return;
    setError(null);
    setRunning(true);
    setResult(null);
    try {
      setResult(await api.runOACode(detail.slug, code));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Run failed.');
    } finally {
      setRunning(false);
    }
  }

  async function handleSubmit() {
    if (!detail) return;
    setError(null);
    setSubmitting(true);
    setResult(null);
    try {
      const res = await api.submitOACode(detail.slug, code);
      setResult(res);
      // Refresh problem detail and list solved badge
      const [updatedDetail] = await Promise.all([api.getOAProblem(detail.slug), loadList()]);
      setDetail(updatedDetail);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Submit failed.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button type="button" onClick={onBack} className="btn-secondary px-3 py-1.5 text-xs">
          ← Back to setup
        </button>
        <p className="margin-note text-[18px]">
          Original practice problems. Not verified past questions of any company.
        </p>
      </div>

      {error && (
        <div className="rounded border border-[#e3b2b2] bg-[var(--err-wash)] px-4 py-2.5 text-sm text-[var(--err-ink)]">
          {error}
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-[290px_1fr]">
        {/* Problem list */}
        <aside className="panel p-3 space-y-3 h-fit lg:max-h-[78vh] lg:overflow-y-auto">
          <div className="grid grid-cols-2 gap-2">
            <select
              aria-label="Difficulty"
              className="field-input text-xs py-1.5"
              value={filterDiff}
              onChange={(e) => setFilterDiff(e.target.value)}
            >
              <option value="">All levels</option>
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
            </select>
            <select
              aria-label="Language"
              className="field-input text-xs py-1.5"
              value={filterLang}
              onChange={(e) => setFilterLang(e.target.value)}
            >
              <option value="">Python + SQL</option>
              <option value="python">Python</option>
              <option value="sql">SQL</option>
            </select>
          </div>

          {loading ? (
            <p className="text-xs text-[var(--ink-muted)] px-1">Loading problems...</p>
          ) : (
            <div className="space-y-1.5">
              {problems.map((p) => {
                const active = p.slug === selectedSlug;
                return (
                  <button
                    key={p.slug}
                    type="button"
                    onClick={() => setSelectedSlug(p.slug)}
                    className={`w-full text-left rounded border px-2.5 py-2 transition-colors ${
                      active
                        ? 'bg-[var(--blue-wash)] border-[var(--blue-ink)]'
                        : 'bg-white border-[var(--rule)] hover:border-[var(--rule-strong)]'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="text-xs font-medium text-[var(--ink)] leading-snug">
                        {p.title}
                      </span>
                      {p.solved && <CheckCircle2 size={13} className="text-[var(--ok-ink)] shrink-0 mt-0.5" />}
                    </div>
                    <div className="flex flex-wrap items-center gap-1 mt-1">
                      <span className="text-[10px] uppercase px-1.5 py-0.5 rounded bg-[#f4f7fc] border border-[var(--rule)] text-[var(--ink-muted)]">
                        {p.language}
                      </span>
                      <span className="text-[10px] capitalize px-1.5 py-0.5 rounded bg-white border border-[var(--rule)] text-[var(--ink-muted)]">
                        {p.difficulty}
                      </span>
                      {p.recommended && (
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-[var(--warn-wash)] border border-[#ebd29d] text-[var(--warn-ink)]">
                          JD match
                        </span>
                      )}
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </aside>

        {/* Workspace */}
        <div className="space-y-4 min-w-0">
          {detail && (
            <>
              <section className="panel p-5 space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h2 className="text-lg font-semibold text-[var(--ink)]">{detail.title}</h2>
                    <div className="flex flex-wrap items-center gap-2 mt-1">
                      <span className="text-[11px] uppercase font-medium px-2 py-0.5 rounded border border-[var(--rule)] bg-[#f4f7fc] text-[var(--ink-muted)]">
                        {detail.language}
                      </span>
                      <span className="text-[11px] capitalize px-2 py-0.5 rounded border border-[var(--rule)] bg-white text-[var(--ink-muted)]">
                        {detail.difficulty}
                      </span>
                      {detail.company_tag && (
                        <span className="text-[11px] px-2 py-0.5 rounded border border-[var(--rule)] bg-[#fafcff] text-[var(--ink-muted)]">
                          {detail.company_tag}
                        </span>
                      )}
                    </div>
                  </div>
                  <span className="text-[11px] text-[var(--ink-muted)]">
                    {detail.sample_count} sample · {detail.hidden_count} hidden tests
                  </span>
                </div>

                <p className="text-sm text-[var(--ink)] leading-relaxed">{detail.statement}</p>
                {detail.constraints && (
                  <p className="text-xs text-[var(--ink-muted)]">
                    <strong>Constraints:</strong> {detail.constraints}
                  </p>
                )}

                <div className="grid gap-2 md:grid-cols-2">
                  {detail.examples.map((ex, i) => (
                    <div key={i} className="panel-subtle p-3 text-xs space-y-1 font-mono">
                      <p className="font-sans font-semibold text-[var(--ink-muted)]">
                        Example {i + 1}
                      </p>
                      <p className="whitespace-pre-wrap text-[var(--ink)]">
                        <span className="font-sans font-medium text-[var(--ink-muted)]">In: </span>
                        {ex.input}
                      </p>
                      <p className="whitespace-pre-wrap text-[var(--ok-ink)]">
                        <span className="font-sans font-medium text-[var(--ink-muted)]">Out: </span>
                        {ex.output}
                      </p>
                      {ex.explanation && (
                        <p className="font-sans text-[11px] text-[var(--ink-muted)]">{ex.explanation}</p>
                      )}
                    </div>
                  ))}
                </div>
                <p className="text-[11px] text-[var(--ink-muted)] border-t border-[var(--rule)] pt-2">
                  {detail.note}
                </p>
              </section>

              <section className="panel overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 bg-[#fafcff] border-b border-[var(--rule)]">
                  <span className="text-xs font-medium text-[var(--ink-muted)]">
                    {detail.language === 'sql' ? 'SQL Editor (SQLite in-memory)' : 'Python 3 Editor (3s timeout)'}
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={running || submitting}
                      onClick={handleRun}
                      className="btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1.5"
                    >
                      <Play size={12} /> {running ? 'Running...' : 'Run samples'}
                    </button>
                    <button
                      type="button"
                      disabled={running || submitting}
                      onClick={handleSubmit}
                      className="btn-primary px-3.5 py-1.5 text-xs inline-flex items-center gap-1.5"
                    >
                      <Send size={12} /> {submitting ? 'Grading...' : 'Submit all'}
                    </button>
                  </div>
                </div>

                <CodeMirror
                  value={code}
                  height="280px"
                  extensions={[detail.language === 'sql' ? sql() : python()]}
                  onChange={(val) => setCode(val)}
                  basicSetup={{
                    lineNumbers: true,
                    highlightActiveLine: true,
                    foldGutter: false,
                  }}
                />
              </section>

              {result && (
                <section className="panel p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      {result.all_passed ? (
                        <CheckCircle2 size={18} className="text-[var(--ok-ink)]" />
                      ) : (
                        <XCircle size={18} className="text-[var(--err-ink)]" />
                      )}
                      <span className="text-sm font-semibold text-[var(--ink)]">
                        {result.passed} / {result.total} tests passed
                      </span>
                    </div>
                    <span className="text-xs text-[var(--ink-muted)] tabular-nums">
                      Total runtime: {result.runtime_ms.toFixed(1)} ms
                    </span>
                  </div>

                  <div className="space-y-2">
                    {result.results.map((tc) => (
                      <div
                        key={tc.index}
                        className={`rounded border px-3 py-2 text-xs ${
                          tc.passed
                            ? 'border-[#b4dcc5] bg-[var(--ok-wash)] text-[var(--ok-ink)]'
                            : 'border-[#e3b2b2] bg-[var(--err-wash)] text-[var(--err-ink)]'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2 font-medium">
                          <span>
                            Test {tc.index} {tc.hidden ? '(hidden)' : '(sample)'} —{' '}
                            {tc.timed_out ? 'Timed out' : tc.passed ? 'Passed' : 'Failed'}
                          </span>
                          <span className="tabular-nums">{tc.runtime_ms.toFixed(1)} ms</span>
                        </div>
                        {tc.error && (
                          <pre className="mt-1 whitespace-pre-wrap font-mono text-[11px] bg-white/70 p-2 rounded border border-[#e3b2b2]">
                            {tc.error}
                          </pre>
                        )}
                        {!tc.hidden && !tc.passed && !tc.error && (
                          <div className="mt-1 grid gap-1 sm:grid-cols-2 font-mono text-[11px]">
                            <span>Expected: {tc.expected}</span>
                            <span>Got: {tc.actual}</span>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </section>
              )}

              {detail.recent_submissions.length > 0 && (
                <section className="panel p-4">
                  <h3 className="text-xs font-semibold text-[var(--ink-muted)] uppercase tracking-wider mb-2">
                    Recent submissions for this problem
                  </h3>
                  <div className="divide-y divide-[var(--rule)] text-xs">
                    {detail.recent_submissions.slice(0, 5).map((s) => (
                      <div key={s.id} className="py-1.5 flex items-center justify-between">
                        <span className={s.passed === s.total ? 'text-[var(--ok-ink)] font-medium' : 'text-[var(--ink)]'}>
                          {s.passed}/{s.total} passed
                        </span>
                        <span className="text-[var(--ink-muted)] tabular-nums">
                          {s.runtime_ms.toFixed(1)} ms · {new Date(s.created_at).toLocaleString()}
                        </span>
                      </div>
                    ))}
                  </div>
                </section>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
