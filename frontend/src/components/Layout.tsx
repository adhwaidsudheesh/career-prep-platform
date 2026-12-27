import { useState, type ReactNode } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import {
  Briefcase,
  Compass,
  FileSearch,
  LogOut,
  Menu,
  Mic,
  TrendingUp,
  X,
} from 'lucide-react';
import { useAuth } from '../lib/auth';

const NAV_ITEMS = [
  {
    to: '/resume',
    label: 'Resume Lab',
    hint: 'Compare resume against a JD',
    icon: FileSearch,
    day: 'Day 1',
  },
  {
    to: '/jobs',
    label: 'Job Board',
    hint: 'Matched roles & Apply links',
    icon: Briefcase,
    day: 'Day 1',
  },
  {
    to: '/interview',
    label: 'Interview Room',
    hint: 'Mock interviews & OA practice',
    icon: Mic,
    day: 'Day 2',
  },
  {
    to: '/roadmaps',
    label: 'Roadmaps',
    hint: 'Career paths & countdown',
    icon: Compass,
    day: 'Day 3',
  },
  {
    to: '/progress',
    label: 'My Progress',
    hint: 'History of everything you did',
    icon: TrendingUp,
    day: 'Day 3',
  },
];

export function Layout({ children }: { children: ReactNode }) {
  const { user, profile, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  const currentNav = NAV_ITEMS.find((n) => location.pathname.startsWith(n.to));

  const sidebarContent = (
    <div className="flex h-full flex-col bg-white border-r border-[var(--rule)]">
      <div className="px-5 py-5 border-b border-[var(--rule)]">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-[15px] font-semibold tracking-tight text-[var(--ink)]">
              Career Notebook
            </p>
            <p className="margin-note text-[18px] leading-tight -mt-0.5">
              one profile, five portals
            </p>
          </div>
          <button
            type="button"
            className="md:hidden p-1.5 rounded border border-[var(--rule)] text-[var(--ink-muted)]"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
          >
            <X size={18} />
          </button>
        </div>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1" aria-label="Portals">
        {NAV_ITEMS.map(({ to, label, hint, icon: Icon, day }) => (
          <NavLink
            key={to}
            to={to}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `block rounded px-3 py-2.5 border transition-colors ${
                isActive
                  ? 'bg-[var(--blue-wash)] border-[var(--blue-ink)] text-[var(--ink)]'
                  : 'border-transparent text-[var(--ink-muted)] hover:bg-[#f4f7fc] hover:text-[var(--ink)]'
              }`
            }
          >
            <div className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-2.5 text-sm font-medium text-[var(--ink)]">
                <Icon size={16} className="shrink-0 text-[var(--blue-ink)]" />
                {label}
              </span>
            </div>
            <p className="mt-0.5 pl-[26px] text-[11.5px] leading-snug text-[var(--ink-muted)]">
              {hint}
            </p>
          </NavLink>
        ))}
      </nav>

      <div className="px-4 py-4 border-t border-[var(--rule)] bg-[#fafcff]">
        {profile?.has_profile ? (
          <div className="mb-3 pb-3 border-b border-[var(--rule)]">
            <p className="text-[11px] uppercase tracking-wider text-[var(--ink-muted)] font-medium">
              Active profile
            </p>
            <p className="text-xs font-medium text-[var(--ink)] mt-0.5 truncate">
              {profile.resume_filename || 'Saved resume'}
            </p>
            <p className="text-[11.5px] text-[var(--ink-muted)] mt-0.5">
              {profile.skills.length} skills · {profile.effective_level}
              {profile.college_years ? ` · ${profile.college_years}` : ''}
            </p>
            <p className="text-[11px] text-[var(--ink-muted)] mt-0.5">
              {profile.internship_count || 0} internship{(profile.internship_count || 0) === 1 ? '' : 's'} · {profile.completeness}% complete
            </p>
          </div>
        ) : (
          <p className="margin-note text-[17px] leading-snug mb-3">
            Upload your resume in Resume Lab to personalize matches.
          </p>
        )}

        <div className="flex items-center justify-between gap-2">
          <div className="min-w-0">
            <p className="text-xs font-medium text-[var(--ink)] truncate">{user?.name}</p>
            <p className="text-[11px] text-[var(--ink-muted)] truncate">{user?.email}</p>
          </div>
          <button
            type="button"
            onClick={logout}
            className="btn-secondary px-2.5 py-1.5 text-xs flex items-center gap-1 shrink-0"
            title="Sign out"
          >
            <LogOut size={13} />
            Out
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[var(--paper)]">
      {/* Desktop sidebar */}
      <aside className="hidden md:block w-[264px] shrink-0 sticky top-0 h-screen no-print">
        {sidebarContent}
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 md:hidden flex no-print">
          <div className="w-[272px] max-w-[85vw] h-full">{sidebarContent}</div>
          <button
            type="button"
            className="flex-1 bg-[#16233b]/30"
            onClick={() => setMobileOpen(false)}
            aria-label="Dismiss navigation overlay"
          />
        </div>
      )}

      {/* Main notebook sheet */}
      <div className="flex-1 min-w-0 flex flex-col notebook-paper">
        <header className="md:hidden sticky top-0 z-30 flex items-center justify-between px-4 py-3 bg-white border-b border-[var(--rule)] no-print">
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="p-1.5 rounded border border-[var(--rule)] text-[var(--ink)]"
            aria-label="Open navigation"
          >
            <Menu size={18} />
          </button>
          <span className="text-sm font-semibold text-[var(--ink)]">
            {currentNav?.label || 'Career Notebook'}
          </span>
          <span className="w-8" />
        </header>

        <main className="flex-1 w-full max-w-[1160px] mx-auto px-4 py-6 md:pl-10 md:pr-8 md:py-8 md:margin-line">
          {children}
        </main>
      </div>
    </div>
  );
}
