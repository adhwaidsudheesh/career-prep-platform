import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../lib/auth';

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password, rememberMe);
      navigate('/jobs');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sign in failed.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen notebook-paper flex items-center justify-center px-4 py-10">
      <div className="w-full max-w-md panel p-7 md:p-8 border-l-4 border-l-[var(--margin-red)]">
        <p className="text-xs uppercase tracking-wider text-[var(--ink-muted)] font-medium">
          Career Notebook
        </p>
        <h1 className="text-2xl font-semibold text-[var(--ink)] mt-1">Sign in</h1>
        <p className="margin-note text-[19px] leading-snug mt-1">
          A friendly login just to remember your resume, shortlist, and practice history.
        </p>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label htmlFor="email" className="block text-sm font-medium text-[var(--ink)] mb-1">
              Email
            </label>
            <input
              id="email"
              type="email"
              required
              autoComplete="email"
              className="field-input"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
            />
          </div>

          <div>
            <label htmlFor="password" className="block text-sm font-medium text-[var(--ink)] mb-1">
              Password
            </label>
            <input
              id="password"
              type="password"
              required
              autoComplete="current-password"
              className="field-input"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="At least 8 characters"
            />
          </div>

          <label className="flex items-center gap-2 text-sm text-[var(--ink-muted)] cursor-pointer select-none">
            <input
              type="checkbox"
              checked={rememberMe}
              onChange={(e) => setRememberMe(e.target.checked)}
              className="h-4 w-4 accent-[var(--blue-ink)]"
            />
            Keep me signed in for 30 days
          </label>

          {error && (
            <div className="rounded border border-[#e3b2b2] bg-[var(--err-wash)] px-3 py-2 text-sm text-[var(--err-ink)]">
              {error}
            </div>
          )}

          <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5 text-sm">
            {submitting ? 'Signing in...' : 'Sign in'}
          </button>
        </form>

        <p className="mt-5 text-sm text-[var(--ink-muted)]">
          New here?{' '}
          <Link to="/register" className="text-[var(--blue-ink)] font-medium underline underline-offset-2">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
}
