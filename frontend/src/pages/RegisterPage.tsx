import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../lib/auth';

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (password.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }
    setSubmitting(true);
    try {
      await register(name, email, password);
      navigate('/resume');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Account creation failed.');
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
        <h1 className="text-2xl font-semibold text-[var(--ink)] mt-1">Create account</h1>
        <p className="margin-note text-[19px] leading-snug mt-1">
          No email verification needed. Your resume stays inside this workspace.
        </p>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label htmlFor="name" className="block text-sm font-medium text-[var(--ink)] mb-1">
              Full name
            </label>
            <input
              id="name"
              type="text"
              required
              autoComplete="name"
              className="field-input"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Aarav Sharma"
            />
          </div>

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
              minLength={8}
              autoComplete="new-password"
              className="field-input"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="At least 8 characters"
            />
          </div>

          {error && (
            <div className="rounded border border-[#e3b2b2] bg-[var(--err-wash)] px-3 py-2 text-sm text-[var(--err-ink)]">
              {error}
            </div>
          )}

          <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5 text-sm">
            {submitting ? 'Creating account...' : 'Create account'}
          </button>
        </form>

        <p className="mt-5 text-sm text-[var(--ink-muted)]">
          Already have an account?{' '}
          <Link to="/login" className="text-[var(--blue-ink)] font-medium underline underline-offset-2">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
