import {
  BookOpen,
  ClipboardCheck,
  LogOut,
  MessageSquare,
  Network,
  Settings,
  Upload,
  UserCheck,
} from 'lucide-react';
import { useState } from 'react';
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { LanguageSwitch, useT } from '@/lib/i18n';
import { useAuth } from '../useAuth';

export function AppShell() {
  const { user, logout } = useAuth();
  const t = useT();
  const location = useLocation();
  const navigate = useNavigate();
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  const handleLogout = async () => {
    setIsLoggingOut(true);
    try {
      await logout();
      navigate('/login', { replace: true });
    } finally {
      setIsLoggingOut(false);
    }
  };

  const navItems = [
    { to: '/notes', label: t.nav.notes, icon: BookOpen },
    { to: '/notes/import', label: t.nav.noteImport, icon: Upload },
    { to: '/tutor', label: t.nav.tutor, icon: MessageSquare },
    { to: '/exams', label: t.nav.exams, icon: ClipboardCheck },
    { to: '/graph', label: t.nav.graph, icon: Network },
    { to: '/settings', label: t.nav.settings, icon: Settings },
    ...(user?.isAdmin ? [{ to: '/approvals', label: t.nav.approvals, icon: UserCheck }] : []),
  ];

  const isNavActive = (to: string) => {
    if (to === '/notes') {
      return (
        location.pathname === '/notes' ||
        (location.pathname.startsWith('/notes/') && !location.pathname.startsWith('/notes/import'))
      );
    }
    return location.pathname === to || location.pathname.startsWith(`${to}/`);
  };

  return (
    <div className="flex min-h-screen flex-col bg-page text-ink md:flex-row">
      <aside className="relative z-10 flex w-full shrink-0 flex-col border-b border-border bg-sidebar md:w-60 md:border-b-0 md:border-r">
        <div className="flex items-center justify-between gap-3 px-4 py-4 md:flex-col md:items-stretch md:gap-4">
          <img src="/logo-lockup.svg" alt={t.common.appName} className="h-8 w-auto" />

          <div className="hidden rounded-field border border-border bg-surface px-3 py-2 md:block">
            <p className="truncate text-xs font-medium text-ink">{t.nav.workspaceLabel}</p>
            {user ? <p className="truncate text-[11.5px] text-muted">{user.email}</p> : null}
          </div>

          <nav
            aria-label={t.nav.mainNavLabel}
            className="flex items-center gap-1 md:flex-col md:items-stretch"
          >
            {navItems.map(({ to, label, icon: Icon }) => {
              const active = isNavActive(to);
              return (
                <Link
                  key={to}
                  to={to}
                  aria-current={active ? 'page' : undefined}
                  className={`inline-flex items-center gap-2.5 rounded-control px-3 py-2 text-[13px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                    active
                      ? 'bg-raised text-ink'
                      : 'text-muted hover:bg-surface hover:text-ink'
                  }`}
                >
                  <Icon
                    className={`h-4 w-4 shrink-0 ${active ? 'text-accent' : 'text-muted'}`}
                    aria-hidden="true"
                  />
                  <span>{label}</span>
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="mt-auto space-y-3 border-t border-border p-4">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11.5px] font-medium text-muted">
              {t.languageSwitch.groupLabel}
            </span>
            <LanguageSwitch />
          </div>

          {user ? (
            <div className="flex items-center justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate text-xs font-medium text-ink">{user.email}</p>
                <p className="text-[11px] text-muted">{t.nav.activeSession}</p>
              </div>
              <button
                type="button"
                disabled={isLoggingOut}
                onClick={() => void handleLogout()}
                className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-2.5 py-1.5 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
              >
                <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{isLoggingOut ? t.nav.signingOut : t.nav.signOut}</span>
              </button>
            </div>
          ) : null}
        </div>
      </aside>

      <main className="min-w-0 flex-1 px-4 py-7 sm:px-8 lg:px-10">
        <div className="mx-auto max-w-6xl">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
