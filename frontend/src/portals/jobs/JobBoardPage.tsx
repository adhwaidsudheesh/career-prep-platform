import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  Bookmark,
  BookmarkCheck,
  ExternalLink,
  FileSpreadsheet,
  Search,
  Sparkles,
  Upload,
} from 'lucide-react';
import { api } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import type {
  ImportSummary,
  JobMatchesResponse,
  ShortlistItem,
  ShortlistStatus,
} from '../../lib/types';

const STATUS_OPTIONS: ShortlistStatus[] = ['saved', 'applied', 'interviewing', 'rejected', 'offer'];

export function JobBoardPage() {
  const { profile } = useAuth();
  const [view, setView] = useState<'matches' | 'shortlist'>('matches');
  const [data, setData] = useState<JobMatchesResponse | null>(null);
  const [shortlist, setShortlist] = useState<ShortlistItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [search, setSearch] = useState('');
  const [department, setDepartment] = useState('');
  const [level, setLevel] = useState('');
  const [region, setRegion] = useState('');
  const [workMode, setWorkMode] = useState('');
  const [postedDays, setPostedDays] = useState('');
  const [includeStale, setIncludeStale] = useState(false);
  const [sortBy, setSortBy] = useState<'match' | 'date'>('match');
  const [page, setPage] = useState(1);

  // Workbook import
  const [showImport, setShowImport] = useState(false);
  const [importing, setImporting] = useState(false);
  const [importSummary, setImportSummary] = useState<ImportSummary | null>(null);

  const loadMatches = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getJobMatches({
        search: search || undefined,
        department: department || undefined,
        level: level || undefined,
        region: region || undefined,
        work_mode: workMode || undefined,
        posted_within_days: postedDays ? Number(postedDays) : undefined,
        include_stale: includeStale,
        sort_by: sortBy,
        page,
        page_size: 15,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load jobs.');
    } finally {
      setLoading(false);
    }
  }, [search, department, level, region, workMode, postedDays, includeStale, sortBy, page]);

  const loadShortlist = useCallback(async () => {
    try {
      setShortlist(await api.listShortlist());
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    if (view === 'matches') {
      loadMatches();
    } else {
      loadShortlist();
    }
  }, [view, loadMatches, loadShortlist]);

  async function toggleShortlist(jobId: number, existingId?: number | null) {
    setError(null);
    try {
      if (existingId) {
        await api.removeShortlist(existingId);
      } else {
        await api.addShortlist(jobId, 'saved');
      }
      await loadMatches();
      await loadShortlist();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not update shortlist.');
    }
  }

  async function changeShortlistStatus(shortlistId: number, status: ShortlistStatus) {
    setError(null);
    try {
      await api.updateShortlist(shortlistId, status);
      await loadMatches();
      await loadShortlist();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not update status.');
    }
  }

  async function handleImport(file?: File) {
    if (!file) return;
    setError(null);
    setImporting(true);
    setImportSummary(null);
    try {
      const summary = await api.importJobsWorkbook(file);
      setImportSummary(summary);
      setPage(1);
      await loadMatches();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Workbook import failed.');
    } finally {
      setImporting(false);
    }
  }

  const totalPages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <div className="space-y-5">
      <header className="border-b border-[var(--rule)] pb-4 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-wider text-[var(--ink-muted)] font-medium">
            Portal 2
          </p>
          <h1 className="text-2xl font-semibold text-[var(--ink)] mt-0.5">Job Board</h1>
          <p className="text-sm text-[var(--ink-muted)] mt-1">
            Jobs ranked from your resume skills, top departments, experience level, and region.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex bg-white border border-[var(--rule)] rounded p-1">
            <button
              type="button"
              onClick={() => setView('matches')}
              className={`px-3 py-1.5 text-sm rounded font-medium ${
                view === 'matches'
                  ? 'bg-[var(--blue-wash)] text-[var(--blue-ink)]'
                  : 'text-[var(--ink-muted)] hover:text-[var(--ink)]'
              }`}
            >
              Matches {data ? `(${data.total})` : ''}
            </button>
            <button
              type="button"
              onClick={() => setView('shortlist')}
              className={`px-3 py-1.5 text-sm rounded font-medium ${
                view === 'shortlist'
                  ? 'bg-[var(--blue-wash)] text-[var(--blue-ink)]'
                  : 'text-[var(--ink-muted)] hover:text-[var(--ink)]'
              }`}
            >
              Shortlist ({shortlist.length})
            </button>
          </div>
          <button
            type="button"
            onClick={() => setShowImport(!showImport)}
            className="btn-secondary px-3 py-2 text-xs flex items-center gap-1.5"
          >
            <FileSpreadsheet size={14} />
            Import workbook
          </button>
        </div>
      </header>

      {showImport && (
        <section className="panel p-4 md:p-5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold text-[var(--ink)]">
                Import job openings Excel workbook (.xlsx)
              </h2>
              <p className="text-xs text-[var(--ink-muted)]">
                Re-runnable and idempotent: upserts by Apply URL hyperlink and deactivates removed jobs.
              </p>
            </div>
            <label className="btn-primary px-3 py-1.5 text-xs flex items-center gap-1.5 cursor-pointer">
              <Upload size={13} />
              {importing ? 'Importing...' : 'Choose .xlsx'}
              <input
                type="file"
                accept=".xlsx"
                className="hidden"
                disabled={importing}
                onChange={(e) => {
                  handleImport(e.target.files?.[0]);
                  e.target.value = '';
                }}
              />
            </label>
          </div>
          {importSummary && (
            <div className="rounded border border-[#b4dcc5] bg-[var(--ok-wash)] p-3 text-xs text-[var(--ok-ink)] space-y-1">
              <p className="font-semibold">
                Import complete: {importSummary.unique_urls} unique URLs from {importSummary.total_rows} rows
              </p>
              <p>
                Inserted {importSummary.inserted}, updated {importSummary.updated}, deactivated{' '}
                {importSummary.deactivated}, no-skills {importSummary.no_skills_count}.
              </p>
            </div>
          )}
        </section>
      )}

      {error && (
        <div className="rounded border border-[#e3b2b2] bg-[var(--err-wash)] px-4 py-3 text-sm text-[var(--err-ink)]">
          {error}
        </div>
      )}

      {!profile?.has_profile && (
        <div className="panel p-4 flex flex-wrap items-center justify-between gap-3 border-l-4 border-l-[var(--blue-ink)]">
          <div className="flex items-center gap-2.5 text-sm text-[var(--ink)]">
            <Sparkles size={16} className="text-[var(--blue-ink)] shrink-0" />
            <span>
              Upload your resume in Resume Lab to unlock personalized match scores and field suggestions.
            </span>
          </div>
          <Link to="/resume" className="btn-primary px-3.5 py-1.5 text-xs">
            Go to Resume Lab
          </Link>
        </div>
      )}

      {view === 'matches' && (
        <>
          {data?.banner?.show && (
            <div className="rounded border border-[#ebd29d] bg-[var(--warn-wash)] px-4 py-3 flex items-start gap-2.5 text-sm text-[var(--warn-ink)]">
              <AlertCircle size={17} className="shrink-0 mt-0.5" />
              <span>{data.banner.message}</span>
            </div>
          )}

          {/* Filters */}
          <section className="panel p-4 space-y-3">
            <div className="grid gap-3 md:grid-cols-4">
              <div className="relative md:col-span-2">
                <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-[var(--ink-muted)]" />
                <input
                  type="text"
                  className="field-input pl-8"
                  placeholder="Search title, company, or skill..."
                  value={search}
                  onChange={(e) => {
                    setSearch(e.target.value);
                    setPage(1);
                  }}
                />
              </div>

              <select
                className="field-input"
                value={department}
                onChange={(e) => {
                  setDepartment(e.target.value);
                  setPage(1);
                }}
                aria-label="Department"
              >
                <option value="">All departments</option>
                {(data?.meta.departments || []).map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>

              <select
                className="field-input"
                value={sortBy}
                onChange={(e) => {
                  setSortBy(e.target.value as 'match' | 'date');
                  setPage(1);
                }}
                aria-label="Sort by"
              >
                <option value="match">Sort: Best match</option>
                <option value="date">Sort: Most recent</option>
              </select>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-5">
              <select
                className="field-input"
                value={level}
                onChange={(e) => {
                  setLevel(e.target.value);
                  setPage(1);
                }}
                aria-label="Level"
              >
                <option value="">All levels</option>
                <option value="Intern">Internship / New Grad</option>
                {(data?.meta.levels || []).map((l) => (
                  <option key={l} value={l}>
                    {l}
                  </option>
                ))}
              </select>

              <select
                className="field-input"
                value={region}
                onChange={(e) => {
                  setRegion(e.target.value);
                  setPage(1);
                }}
                aria-label="Region"
              >
                <option value="">All regions</option>
                {(data?.meta.regions || []).map((r) => (
                  <option key={r} value={r}>
                    {r}
                  </option>
                ))}
              </select>

              <select
                className="field-input"
                value={workMode}
                onChange={(e) => {
                  setWorkMode(e.target.value);
                  setPage(1);
                }}
                aria-label="Work mode"
              >
                <option value="">All work modes</option>
                {(data?.meta.work_modes || []).map((w) => (
                  <option key={w} value={w}>
                    {w}
                  </option>
                ))}
              </select>

              <select
                className="field-input"
                value={postedDays}
                onChange={(e) => {
                  setPostedDays(e.target.value);
                  setPage(1);
                }}
                aria-label="Posted date"
              >
                <option value="">Any posted date</option>
                <option value="7">Posted within 7 days</option>
                <option value="14">Posted within 14 days</option>
                <option value="30">Posted within 30 days</option>
              </select>

              <label className="flex items-center gap-2 text-xs text-[var(--ink-muted)] px-2 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={includeStale}
                  onChange={(e) => {
                    setIncludeStale(e.target.checked);
                    setPage(1);
                  }}
                  className="accent-[var(--blue-ink)]"
                />
                Include stale postings
              </label>
            </div>
          </section>

          {/* Results */}
          {loading ? (
            <div className="panel p-8 text-center text-sm text-[var(--ink-muted)]">
              Ranking jobs against your profile...
            </div>
          ) : data && data.meta.total_active_jobs === 0 ? (
            <div className="panel p-8 text-center space-y-2">
              <p className="text-base font-medium text-[var(--ink)]">
                No jobs imported yet.
              </p>
              <p className="margin-note text-[20px]">
                Click &ldquo;Import workbook&rdquo; above or run{' '}
                <code className="font-mono text-xs bg-[#edf2f9] px-1.5 py-0.5 rounded">
                  python scripts\import_jobs.py data\jobs_seed.xlsx
                </code>
              </p>
            </div>
          ) : !data || data.items.length === 0 ? (
            <div className="panel p-8 text-center space-y-2">
              <p className="text-sm font-medium text-[var(--ink)]">
                No roles match these filters yet.
              </p>
              <p className="margin-note text-[20px]">
                Try widening region to Global Remote or clearing the department filter.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {data.items.map((job) => (
                <article key={job.id} className="panel p-4 md:p-5 space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <h2 className="text-[16px] font-semibold text-[var(--ink)]">
                          {job.title}
                        </h2>
                        <span className="text-[11px] px-2 py-0.5 rounded border border-[var(--rule)] bg-[#f4f7fc] text-[var(--ink-muted)] font-medium">
                          {job.department}
                        </span>
                        <span className="text-[11px] px-2 py-0.5 rounded border border-[var(--rule)] bg-white text-[var(--ink-muted)]">
                          {job.level}
                        </span>
                        {job.is_internship && (
                          <span className="text-[11px] px-2 py-0.5 rounded border border-[#b4dcc5] bg-[var(--ok-wash)] text-[var(--ok-ink)] font-medium">
                            Intern / New Grad
                          </span>
                        )}
                        {job.is_stretch && (
                          <span className="text-[11px] px-2 py-0.5 rounded border border-[#ebd29d] bg-[var(--warn-wash)] text-[var(--warn-ink)] font-medium">
                            Stretch
                          </span>
                        )}
                        {job.limited_data && (
                          <span className="text-[11px] px-2 py-0.5 rounded border border-[var(--rule)] bg-[#f2f4f8] text-[var(--ink-muted)]">
                            Limited data
                          </span>
                        )}
                      </div>
                      <p className="text-sm text-[var(--ink-muted)] mt-0.5">
                        {job.company}
                        {job.location ? ` · ${job.location}` : ''}
                        {job.region ? ` · ${job.region}` : ''}
                        {job.work_mode ? ` · ${job.work_mode}` : ''}
                      </p>
                    </div>

                    <div className="flex items-center gap-2 shrink-0">
                      <div className="border border-[var(--blue-ink)]/40 bg-[var(--blue-wash)] rounded px-2.5 py-1 text-center">
                        <span className="text-sm font-semibold text-[var(--blue-ink)] tabular-nums">
                          {Math.round(job.match_score)}%
                        </span>
                        <span className="block text-[10px] text-[var(--ink-muted)] leading-none">
                          fit est.
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Reason string */}
                  <p className="text-xs text-[var(--ink)] bg-[#f8fafd] border border-[var(--rule)] rounded px-3 py-2 leading-relaxed">
                    {job.reason}
                  </p>

                  {/* Skill chips */}
                  {(job.matched_skills.length > 0 || job.missing_skills.length > 0) && (
                    <div className="flex flex-wrap gap-1.5">
                      {job.matched_skills.slice(0, 6).map((s) => (
                        <span
                          key={s}
                          className="text-[11px] px-2 py-0.5 rounded border border-[#b4dcc5] bg-[var(--ok-wash)] text-[var(--ok-ink)]"
                        >
                          {s}
                        </span>
                      ))}
                      {job.missing_skills.slice(0, 5).map((s) => (
                        <span
                          key={s}
                          className="text-[11px] px-2 py-0.5 rounded border border-[#edd0d0] bg-[var(--err-wash)] text-[var(--err-ink)]"
                        >
                          Missing: {s}
                        </span>
                      ))}
                    </div>
                  )}

                  {/* Actions */}
                  <div className="pt-2 border-t border-[var(--rule)] flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <a
                        href={job.apply_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="btn-primary px-3.5 py-1.5 text-xs inline-flex items-center gap-1.5"
                      >
                        Apply <ExternalLink size={12} />
                      </a>

                      <button
                        type="button"
                        onClick={() => toggleShortlist(job.id, job.shortlist_id)}
                        className="btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1.5"
                      >
                        {job.shortlist_id ? (
                          <>
                            <BookmarkCheck size={13} className="text-[var(--blue-ink)]" />
                            Saved
                          </>
                        ) : (
                          <>
                            <Bookmark size={13} />
                            Save
                          </>
                        )}
                      </button>

                      {job.shortlist_id && (
                        <select
                          aria-label="Shortlist status"
                          className="text-xs border border-[var(--rule-strong)] rounded px-2 py-1.5 bg-white text-[var(--ink)]"
                          value={job.shortlist_status || 'saved'}
                          onChange={(e) =>
                            changeShortlistStatus(job.shortlist_id!, e.target.value as ShortlistStatus)
                          }
                        >
                          {STATUS_OPTIONS.map((st) => (
                            <option key={st} value={st}>
                              {st.charAt(0).toUpperCase() + st.slice(1)}
                            </option>
                          ))}
                        </select>
                      )}

                      <Link
                        to={`/resume?job=${job.id}`}
                        className="text-xs text-[var(--blue-ink)] hover:underline px-2 py-1"
                      >
                        Analyze JD
                      </Link>
                    </div>

                    <div className="text-[11px] text-[var(--ink-muted)]">
                      {job.min_exp !== null && job.min_exp !== undefined ? `${job.min_exp}+ yrs · ` : ''}
                      {job.posting_status}
                      {job.posted_on ? ` · ${new Date(job.posted_on).toLocaleDateString()}` : ''}
                    </div>
                  </div>
                </article>
              ))}

              {/* Pagination */}
              {totalPages > 1 && (
                <div className="flex items-center justify-between pt-2">
                  <button
                    type="button"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    className="btn-secondary px-3 py-1.5 text-xs disabled:opacity-40"
                  >
                    Previous
                  </button>
                  <span className="text-xs text-[var(--ink-muted)]">
                    Page {page} of {totalPages} ({data.total} jobs)
                  </span>
                  <button
                    type="button"
                    disabled={page >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                    className="btn-secondary px-3 py-1.5 text-xs disabled:opacity-40"
                  >
                    Next
                  </button>
                </div>
              )}
            </div>
          )}
        </>
      )}

      {view === 'shortlist' && (
        <section className="panel p-5">
          <h2 className="text-base font-semibold text-[var(--ink)] mb-4">Your shortlisted jobs</h2>
          {shortlist.length === 0 ? (
            <p className="margin-note text-[20px]">
              No shortlisted jobs yet. Click &ldquo;Save&rdquo; on any role in Matches.
            </p>
          ) : (
            <div className="divide-y divide-[var(--rule)]">
              {shortlist.map((item) => (
                <div
                  key={item.id}
                  className="py-3.5 flex flex-wrap items-center justify-between gap-3"
                >
                  <div>
                    <p className="text-sm font-semibold text-[var(--ink)]">{item.job.title}</p>
                    <p className="text-xs text-[var(--ink-muted)]">
                      {item.job.company} · {item.job.department} · {item.job.region || 'Unspecified'}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <select
                      aria-label="Status"
                      className="text-xs border border-[var(--rule-strong)] rounded px-2 py-1.5 bg-white text-[var(--ink)]"
                      value={item.status}
                      onChange={(e) => changeShortlistStatus(item.id, e.target.value as ShortlistStatus)}
                    >
                      {STATUS_OPTIONS.map((st) => (
                        <option key={st} value={st}>
                          {st.charAt(0).toUpperCase() + st.slice(1)}
                        </option>
                      ))}
                    </select>
                    <Link
                      to={`/resume?job=${item.job_id}`}
                      className="btn-secondary px-2.5 py-1.5 text-xs"
                    >
                      Analyze JD
                    </Link>
                    <a
                      href={item.job.apply_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn-primary px-2.5 py-1.5 text-xs inline-flex items-center gap-1"
                    >
                      Apply <ExternalLink size={11} />
                    </a>
                    <button
                      type="button"
                      onClick={() => toggleShortlist(item.job_id, item.id)}
                      className="text-xs text-[var(--err-ink)] px-2 py-1 hover:underline"
                    >
                      Remove
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
