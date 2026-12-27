import { useEffect, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  CheckCircle2,
  Clock,
  FileText,
  History,
  Plus,
  Save,
  Upload,
  X,
} from 'lucide-react';
import { api } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import type {
  AnalysisResponse,
  AnalysisSummary,
  ExperienceLevel,
  RegionPreference,
  ShortlistItem,
} from '../../lib/types';

type Tab = 'profile' | 'analyze' | 'history';

export function ResumeLabPage() {
  const { profile, setProfile } = useAuth();
  const [searchParams] = useSearchParams();
  const preselectedJobId = searchParams.get('job');

  const [tab, setTab] = useState<Tab>(preselectedJobId ? 'analyze' : 'profile');
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Profile editor state
  const [pasteResume, setPasteResume] = useState('');
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [skillsDraft, setSkillsDraft] = useState<string[]>([]);
  const [newSkill, setNewSkill] = useState('');
  const [yearsDraft, setYearsDraft] = useState<string>('');
  const [levelOverrideDraft, setLevelOverrideDraft] = useState<ExperienceLevel | ''>('');
  const [regionDraft, setRegionDraft] = useState<RegionPreference>('India');
  const [educationDraft, setEducationDraft] = useState('');
  const [projectsDraft, setProjectsDraft] = useState('');
  const [experienceDraft, setExperienceDraft] = useState('');
  const [internshipsDraft, setInternshipsDraft] = useState('');

  // Analyze state
  const [shortlist, setShortlist] = useState<ShortlistItem[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string>(preselectedJobId || '');
  const [selectedJobLabel, setSelectedJobLabel] = useState<string>('');
  const [jdText, setJdText] = useState('');
  const [analyzing, setAnalyzing] = useState(false);
  const [analysisResult, setAnalysisResult] = useState<AnalysisResponse | null>(null);

  // History state
  const [history, setHistory] = useState<AnalysisSummary[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(false);

  useEffect(() => {
    if (profile) {
      setSkillsDraft(profile.skills || []);
      setYearsDraft(profile.years_experience !== null && profile.years_experience !== undefined ? String(profile.years_experience) : '');
      setLevelOverrideDraft(profile.level_override || '');
      setRegionDraft(profile.preferred_region || 'India');
      setEducationDraft((profile.parsed_json?.education || []).join('\n'));
      setProjectsDraft((profile.parsed_json?.projects || []).join('\n'));
      setExperienceDraft((profile.parsed_json?.work_experience || []).join('\n'));
      setInternshipsDraft((profile.parsed_json?.internships || []).join('\n'));
    }
  }, [profile]);

  useEffect(() => {
    api.listShortlist().then(setShortlist).catch(() => {});
  }, []);

  useEffect(() => {
    if (preselectedJobId) {
      setTab('analyze');
      setSelectedJobId(preselectedJobId);
      const numericId = Number(preselectedJobId);
      if (!Number.isNaN(numericId)) {
        api
          .getJob(numericId)
          .then((job) => {
            setSelectedJobLabel(`${job.title} — ${job.company}`);
            setJdText((prev) => prev || job.synthetic_jd);
          })
          .catch(() => {});
      }
    }
  }, [preselectedJobId]);

  useEffect(() => {
    if (tab === 'history') {
      loadHistory();
    }
  }, [tab]);

  async function loadHistory() {
    setLoadingHistory(true);
    try {
      setHistory(await api.listAnalyses());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load history.');
    } finally {
      setLoadingHistory(false);
    }
  }

  async function handleFileUpload(file?: File) {
    if (!file) return;
    setError(null);
    setNotice(null);
    setUploading(true);
    try {
      const updated = await api.uploadProfileFile(file);
      setProfile(updated);
      setNotice(`Parsed ${file.name}. Review and edit your skills, level, and fields below.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed.');
    } finally {
      setUploading(false);
    }
  }

  async function handlePasteUpload() {
    if (pasteResume.trim().length < 20) {
      setError('Paste at least 20 characters of your resume.');
      return;
    }
    setError(null);
    setNotice(null);
    setUploading(true);
    try {
      const updated = await api.uploadProfileText(pasteResume, 'pasted_resume.txt');
      setProfile(updated);
      setPasteResume('');
      setNotice('Resume parsed and saved. Review the extracted details below.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not parse resume.');
    } finally {
      setUploading(false);
    }
  }

  function addSkill() {
    const cleaned = newSkill.trim();
    if (!cleaned) return;
    if (!skillsDraft.some((s) => s.toLowerCase() === cleaned.toLowerCase())) {
      setSkillsDraft([...skillsDraft, cleaned]);
    }
    setNewSkill('');
  }

  async function handleSaveProfile(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setSaving(true);
    try {
      const parsedYears = yearsDraft.trim() === '' ? null : Number(yearsDraft);
      const updated = await api.updateProfile({
        skills: skillsDraft,
        years_experience: parsedYears !== null && !Number.isNaN(parsedYears) ? parsedYears : null,
        level_override: levelOverrideDraft === '' ? null : levelOverrideDraft,
        preferred_region: regionDraft,
        education: educationDraft.split('\n').map((s) => s.trim()).filter(Boolean),
        projects: projectsDraft.split('\n').map((s) => s.trim()).filter(Boolean),
        work_experience: experienceDraft.split('\n').map((s) => s.trim()).filter(Boolean),
        internships: internshipsDraft.split('\n').map((s) => s.trim()).filter(Boolean),
      });
      setProfile(updated);
      setNotice('Profile saved and job field recommendations updated.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save profile.');
    } finally {
      setSaving(false);
    }
  }

  async function handleJdUpload(file?: File) {
    if (!file) return;
    setError(null);
    try {
      const res = await api.uploadJdFile(file);
      setJdText(res.text);
      setNotice(`Loaded JD from ${res.filename}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not read JD file.');
    }
  }

  async function handleRunAnalysis(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setAnalyzing(true);
    try {
      const jobIdNum = selectedJobId ? Number(selectedJobId) : undefined;
      const result = await api.runAnalysis({
        jd_text: jdText.trim() || undefined,
        job_id: jobIdNum && !Number.isNaN(jobIdNum) ? jobIdNum : undefined,
      });
      setAnalysisResult(result);
      setNotice('Analysis saved to your history.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Analysis failed.');
    } finally {
      setAnalyzing(false);
    }
  }

  async function openHistoryItem(id: number) {
    setError(null);
    try {
      const res = await api.getAnalysis(id);
      setAnalysisResult(res);
      setTab('analyze');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not open analysis.');
    }
  }

  return (
    <div className="space-y-6">
      <header className="border-b border-[var(--rule)] pb-4 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-wider text-[var(--ink-muted)] font-medium">
            Portal 1
          </p>
          <h1 className="text-2xl font-semibold text-[var(--ink)] mt-0.5">Resume Lab</h1>
          <p className="text-sm text-[var(--ink-muted)] mt-1">
            Maintain your shared resume profile, then compare it against any job description.
          </p>
        </div>

        <div className="flex items-center gap-1 bg-white border border-[var(--rule)] rounded p-1">
          {[
            { id: 'profile', label: 'My profile', icon: FileText },
            { id: 'analyze', label: 'Analyze vs JD', icon: CheckCircle2 },
            { id: 'history', label: 'Saved analyses', icon: History },
          ].map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id as Tab)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded text-sm font-medium transition-colors ${
                tab === id
                  ? 'bg-[var(--blue-wash)] text-[var(--blue-ink)] border border-[var(--blue-ink)]/30'
                  : 'text-[var(--ink-muted)] hover:text-[var(--ink)]'
              }`}
            >
              <Icon size={14} />
              {label}
            </button>
          ))}
        </div>
      </header>

      {error && (
        <div className="rounded border border-[#e3b2b2] bg-[var(--err-wash)] px-4 py-3 text-sm text-[var(--err-ink)]">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded border border-[#b4dcc5] bg-[var(--ok-wash)] px-4 py-3 text-sm text-[var(--ok-ink)]">
          {notice}
        </div>
      )}

      {/* TAB 1: Profile */}
      {tab === 'profile' && (
        <div className="space-y-6">
          <section className="panel p-5 md:p-6">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
              <div>
                <h2 className="text-base font-semibold text-[var(--ink)]">
                  Upload or paste your resume
                </h2>
                <p className="text-xs text-[var(--ink-muted)] mt-0.5">
                  Supported: PDF, DOCX, TXT. Parsing is local and never sent to third parties.
                </p>
              </div>
              <label className="btn-primary px-3.5 py-2 text-sm flex items-center gap-2 cursor-pointer">
                <Upload size={15} />
                {uploading ? 'Parsing...' : 'Upload file'}
                <input
                  type="file"
                  accept=".pdf,.docx,.txt"
                  className="hidden"
                  disabled={uploading}
                  onChange={(e) => {
                    handleFileUpload(e.target.files?.[0]);
                    e.target.value = '';
                  }}
                />
              </label>
            </div>

            <textarea
              rows={5}
              className="field-input font-mono text-xs"
              placeholder="Or paste your resume text here..."
              value={pasteResume}
              onChange={(e) => setPasteResume(e.target.value)}
            />
            <div className="mt-3 flex items-center justify-between gap-3">
              <p className="margin-note text-[18px]">
                Parsing is imperfect — your edits below always win.
              </p>
              <button
                type="button"
                disabled={uploading || pasteResume.trim().length < 20}
                onClick={handlePasteUpload}
                className="btn-secondary px-3.5 py-1.5 text-sm"
              >
                Parse pasted text
              </button>
            </div>
          </section>

          {profile?.has_profile && (
            <form onSubmit={handleSaveProfile} className="space-y-6">
              {/* Top 3 inferred fields */}
              <section className="panel p-5 md:p-6">
                <div className="flex flex-wrap items-baseline justify-between gap-2 mb-3">
                  <div>
                    <h2 className="text-base font-semibold text-[var(--ink)]">
                      Top 3 suggested departments
                    </h2>
                    <p className="text-xs text-[var(--ink-muted)] mt-0.5">
                      Categorized as <strong className="text-[var(--ink)] capitalize">{profile.effective_level}</strong>
                      {profile.college_years ? ` · College: ${profile.college_years}` : ''}
                      {profile.is_current_student && profile.graduation_year ? ` (Class of ${profile.graduation_year} student)` : ''}
                      {` · ${profile.internship_count || 0} internship${(profile.internship_count || 0) === 1 ? '' : 's'} detected`}
                    </p>
                  </div>
                  <span className="text-xs text-[var(--ink-muted)]">
                    Completeness: {profile.completeness}%
                  </span>
                </div>
                {profile.fields.length ? (
                  <div className="grid gap-3 md:grid-cols-3">
                    {profile.fields.map((field, idx) => (
                      <div key={field.department} className="panel-subtle p-3.5">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-medium text-[var(--blue-ink)]">
                            #{idx + 1} match
                          </span>
                          <span className="text-[11px] text-[var(--ink-muted)]">
                            score {field.score.toFixed(2)}
                          </span>
                        </div>
                        <p className="text-sm font-semibold text-[var(--ink)] mt-1">
                          {field.department}
                        </p>
                        <p className="text-xs text-[var(--ink-muted)] mt-1 leading-relaxed">
                          {field.reason}
                        </p>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="margin-note text-[19px]">
                    Add a few skills below and save to see which departments fit best.
                  </p>
                )}
              </section>

              {/* Editable level, region, skills */}
              <section className="panel p-5 md:p-6 space-y-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h2 className="text-base font-semibold text-[var(--ink)]">
                    Edit &amp; confirm profile
                  </h2>
                  <button
                    type="submit"
                    disabled={saving}
                    className="btn-primary px-4 py-2 text-sm flex items-center gap-1.5"
                  >
                    <Save size={14} />
                    {saving ? 'Saving...' : 'Save changes'}
                  </button>
                </div>

                <div className="grid gap-4 md:grid-cols-3">
                  <div>
                    <label htmlFor="years-exp" className="block text-xs font-medium text-[var(--ink-muted)] mb-1">
                      Years of experience
                    </label>
                    <input
                      id="years-exp"
                      type="number"
                      step="0.5"
                      min="0"
                      max="40"
                      className="field-input"
                      placeholder="e.g. 0, 0.5, 2"
                      value={yearsDraft}
                      onChange={(e) => setYearsDraft(e.target.value)}
                    />
                    <p className="text-[11px] text-[var(--ink-muted)] mt-1">
                      Auto-guessed level: <strong>{profile.level_guess}</strong>
                    </p>
                  </div>

                  <div>
                    <label htmlFor="level-override" className="block text-xs font-medium text-[var(--ink-muted)] mb-1">
                      Level override
                    </label>
                    <select
                      id="level-override"
                      className="field-input"
                      value={levelOverrideDraft}
                      onChange={(e) => setLevelOverrideDraft(e.target.value as ExperienceLevel | '')}
                    >
                      <option value="">Use auto guess ({profile.level_guess})</option>
                      <option value="fresher">Fresher (under 1.5 yrs)</option>
                      <option value="junior">Junior (1.5 to 3 yrs)</option>
                      <option value="senior">Senior (over 3 yrs)</option>
                    </select>
                  </div>

                  <div>
                    <label htmlFor="pref-region" className="block text-xs font-medium text-[var(--ink-muted)] mb-1">
                      Preferred region
                    </label>
                    <select
                      id="pref-region"
                      className="field-input"
                      value={regionDraft}
                      onChange={(e) => setRegionDraft(e.target.value as RegionPreference)}
                    >
                      <option value="India">India</option>
                      <option value="Global Remote">Global Remote</option>
                      <option value="Either">Either (India or Global Remote)</option>
                    </select>
                  </div>
                </div>

                {/* Skills */}
                <div>
                  <label className="block text-xs font-medium text-[var(--ink-muted)] mb-2">
                    Skills ({skillsDraft.length})
                  </label>
                  <div className="flex flex-wrap gap-1.5 mb-2.5">
                    {skillsDraft.map((skill) => (
                      <span
                        key={skill}
                        className="inline-flex items-center gap-1 rounded border border-[var(--rule-strong)] bg-[var(--blue-wash)] px-2.5 py-1 text-xs font-medium text-[var(--ink)]"
                      >
                        {skill}
                        <button
                          type="button"
                          onClick={() => setSkillsDraft(skillsDraft.filter((s) => s !== skill))}
                          aria-label={`Remove ${skill}`}
                          className="text-[var(--ink-muted)] hover:text-[var(--err-ink)]"
                        >
                          <X size={12} />
                        </button>
                      </span>
                    ))}
                  </div>
                  <div className="flex gap-2 max-w-sm">
                    <input
                      type="text"
                      className="field-input"
                      placeholder="Add skill (e.g. Airflow, React)"
                      value={newSkill}
                      onChange={(e) => setNewSkill(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') {
                          e.preventDefault();
                          addSkill();
                        }
                      }}
                    />
                    <button
                      type="button"
                      onClick={addSkill}
                      className="btn-secondary px-3 py-1.5 text-sm flex items-center gap-1 shrink-0"
                    >
                      <Plus size={14} /> Add
                    </button>
                  </div>
                </div>

                {/* Editable sections */}
                <div className="grid gap-4 md:grid-cols-2">
                  <div>
                    <label className="block text-xs font-medium text-[var(--ink-muted)] mb-1">
                      Education (one per line)
                    </label>
                    <textarea
                      rows={3}
                      className="field-input text-xs"
                      value={educationDraft}
                      onChange={(e) => setEducationDraft(e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-[var(--ink-muted)] mb-1">
                      Internships (one per line)
                    </label>
                    <textarea
                      rows={3}
                      className="field-input text-xs"
                      value={internshipsDraft}
                      onChange={(e) => setInternshipsDraft(e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-[var(--ink-muted)] mb-1">
                      Projects (one per line)
                    </label>
                    <textarea
                      rows={4}
                      className="field-input text-xs"
                      value={projectsDraft}
                      onChange={(e) => setProjectsDraft(e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-[var(--ink-muted)] mb-1">
                      Work experience (one per line)
                    </label>
                    <textarea
                      rows={4}
                      className="field-input text-xs"
                      value={experienceDraft}
                      onChange={(e) => setExperienceDraft(e.target.value)}
                    />
                  </div>
                </div>
              </section>
            </form>
          )}
        </div>
      )}

      {/* TAB 2: Analyze vs JD */}
      {tab === 'analyze' && (
        <div className="space-y-6">
          <form onSubmit={handleRunAnalysis} className="panel p-5 md:p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-[var(--ink)]">
                  Compare resume against a job description
                </h2>
                <p className="text-xs text-[var(--ink-muted)] mt-0.5">
                  {profile?.has_profile
                    ? `Using your saved profile (${profile.skills.length} skills, ${profile.effective_level}).`
                    : 'No profile saved yet — upload your resume in "My profile" first.'}
                </p>
              </div>
              <label className="btn-secondary px-3 py-1.5 text-xs flex items-center gap-1.5 cursor-pointer">
                <Upload size={13} />
                Upload JD file
                <input
                  type="file"
                  accept=".pdf,.docx,.txt"
                  className="hidden"
                  onChange={(e) => {
                    handleJdUpload(e.target.files?.[0]);
                    e.target.value = '';
                  }}
                />
              </label>
            </div>

            {shortlist.length > 0 && (
              <div>
                <label htmlFor="shortlist-pick" className="block text-xs font-medium text-[var(--ink-muted)] mb-1">
                  Pick a shortlisted job (optional)
                </label>
                <select
                  id="shortlist-pick"
                  className="field-input max-w-xl"
                  value={selectedJobId}
                  onChange={(e) => {
                    const val = e.target.value;
                    setSelectedJobId(val);
                    const found = shortlist.find((s) => String(s.job_id) === val);
                    if (found) {
                      setSelectedJobLabel(`${found.job.title} — ${found.job.company}`);
                      setJdText(found.job.synthetic_jd);
                    } else {
                      setSelectedJobLabel('');
                    }
                  }}
                >
                  <option value="">Paste a custom job description instead</option>
                  {shortlist.map((item) => (
                    <option key={item.id} value={String(item.job_id)}>
                      {item.job.title} — {item.job.company} ({item.status})
                    </option>
                  ))}
                </select>
                {selectedJobLabel && (
                  <p className="margin-note text-[17px] mt-1">
                    Loaded synthetic tags for {selectedJobLabel}. Paste the full JD below for a deeper analysis.
                  </p>
                )}
              </div>
            )}

            <div>
              <label htmlFor="jd-text" className="block text-xs font-medium text-[var(--ink-muted)] mb-1">
                Job description text
              </label>
              <textarea
                id="jd-text"
                rows={7}
                className="field-input"
                placeholder="Paste the full job description here (or select a shortlisted job above)..."
                value={jdText}
                onChange={(e) => setJdText(e.target.value)}
              />
            </div>

            <div className="flex justify-end">
              <button
                type="submit"
                disabled={analyzing || (!jdText.trim() && !selectedJobId)}
                className="btn-primary px-5 py-2 text-sm"
              >
                {analyzing ? 'Analyzing...' : 'Run fit analysis'}
              </button>
            </div>
          </form>

          {analysisResult && <AnalysisReport result={analysisResult} />}
        </div>
      )}

      {/* TAB 3: History */}
      {tab === 'history' && (
        <section className="panel p-5 md:p-6">
          <h2 className="text-base font-semibold text-[var(--ink)] mb-4">Saved analyses</h2>
          {loadingHistory ? (
            <p className="text-sm text-[var(--ink-muted)]">Loading history...</p>
          ) : history.length === 0 ? (
            <p className="margin-note text-[20px]">
              No analyses saved yet. Run your first comparison under &ldquo;Analyze vs JD&rdquo;.
            </p>
          ) : (
            <div className="divide-y divide-[var(--rule)]">
              {history.map((item) => (
                <div
                  key={item.id}
                  className="py-3 flex flex-wrap items-center justify-between gap-3"
                >
                  <div>
                    <p className="text-sm font-medium text-[var(--ink)]">
                      {item.jd_title || 'Job description analysis'}
                    </p>
                    <p className="text-xs text-[var(--ink-muted)] flex items-center gap-1 mt-0.5">
                      <Clock size={12} />
                      {new Date(item.created_at).toLocaleString()}
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="text-sm font-semibold text-[var(--blue-ink)] tabular-nums">
                      {item.score}/100
                    </span>
                    <button
                      type="button"
                      onClick={() => openHistoryItem(item.id)}
                      className="btn-secondary px-3 py-1 text-xs"
                    >
                      Open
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

function AnalysisReport({ result }: { result: AnalysisResponse }) {
  const breakdown = [
    { label: 'Skills', value: result.scores.skills },
    { label: 'Experience', value: result.scores.experience },
    { label: 'Responsibilities', value: result.scores.responsibilities },
    { label: 'Education', value: result.scores.education },
    { label: 'Text similarity', value: result.scores.semantic_similarity },
  ];

  return (
    <div className="space-y-5">
      <section className="panel p-5 md:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[var(--rule)] pb-4">
          <div>
            <p className="text-xs uppercase tracking-wider text-[var(--ink-muted)] font-medium">
              {result.label}
            </p>
            <h3 className="text-lg font-semibold text-[var(--ink)] mt-0.5">
              {result.jd_title || 'Job description fit report'}
            </h3>
            <p className="margin-note text-[17px] mt-0.5">
              Estimate based on text and skill overlap — not an ATS score.
            </p>
          </div>
          <div className="border border-[var(--blue-ink)] bg-[var(--blue-wash)] rounded px-5 py-2.5 text-center">
            <p className="text-3xl font-semibold text-[var(--blue-ink)] tabular-nums">
              {result.overall_score}
            </p>
            <p className="text-[11px] text-[var(--ink-muted)]">out of 100</p>
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-5 mt-4">
          {breakdown.map((b) => (
            <div key={b.label}>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-[var(--ink-muted)]">{b.label}</span>
                <span className="font-medium text-[var(--ink)] tabular-nums">{b.value}%</span>
              </div>
              <div className="h-2 bg-[#e8eef7] rounded-sm overflow-hidden">
                <div className="h-full bg-[var(--blue-ink)]" style={{ width: `${b.value}%` }} />
              </div>
            </div>
          ))}
        </div>
      </section>

      <div className="grid gap-5 md:grid-cols-2">
        <section className="panel p-5">
          <h4 className="text-sm font-semibold text-[var(--ink)] mb-3">
            Matched skills ({result.matched_skills.length})
          </h4>
          {result.matched_skills.length ? (
            <div className="flex flex-wrap gap-1.5">
              {result.matched_skills.map((m) => (
                <span
                  key={m.skill}
                  className="rounded border border-[#b4dcc5] bg-[var(--ok-wash)] px-2.5 py-1 text-xs font-medium text-[var(--ok-ink)]"
                >
                  {m.skill}
                </span>
              ))}
            </div>
          ) : (
            <p className="text-xs text-[var(--ink-muted)]">No exact skill matches found.</p>
          )}
        </section>

        <section className="panel p-5">
          <h4 className="text-sm font-semibold text-[var(--ink)] mb-3">
            Missing skills ({result.missing_skills.length})
          </h4>
          {result.missing_skills.length ? (
            <div className="space-y-2">
              {result.missing_skills.map((m) => (
                <div key={m.skill} className="border border-[#edd0d0] bg-[var(--err-wash)] rounded px-3 py-2">
                  <p className="text-xs font-semibold text-[var(--err-ink)]">{m.skill}</p>
                  <p className="text-xs text-[var(--ink)] mt-0.5">{m.recommendation}</p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-[var(--ok-ink)]">No missing required skills detected.</p>
          )}
        </section>
      </div>

      {result.resume_improvements.length > 0 && (
        <section className="panel p-5">
          <h4 className="text-sm font-semibold text-[var(--ink)] mb-3">Resume improvements</h4>
          <div className="grid gap-3 md:grid-cols-2">
            {result.resume_improvements.map((imp, idx) => (
              <div key={idx} className="panel-subtle p-3.5">
                <p className="text-xs font-semibold text-[var(--blue-ink)]">{imp.area}</p>
                <p className="text-xs text-[var(--ink)] mt-1">{imp.suggestion}</p>
                <p className="text-[11px] text-[var(--ink-muted)] mt-1">{imp.rationale}</p>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
