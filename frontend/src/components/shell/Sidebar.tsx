// Derived from LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import { LogOut, PanelLeftCloseIcon, PlusIcon, SearchIcon, SettingsIcon, type LucideIcon } from 'lucide-react';
import { useState, type ReactNode } from 'react';
import { Link, NavLink } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Hint } from '@/components/ui/hint';
import { Input } from '@/components/ui/input';
import { LanguageSwitch, useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { OverlayScrollArea } from './OverlayScrollArea';
import { useSidebar } from './sidebar-context';
import { TailorMark } from './TailorMark';

export interface SidebarNavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  active: boolean;
}

export interface SidebarAction {
  to: string;
  label: string;
  icon?: LucideIcon;
}

/** The one row language of the sidebar: quiet, uppercase, 12px grid. */
const ROW =
  'flex min-w-0 w-full items-center gap-1.5 rounded-md px-2 py-1.5 text-xs uppercase tracking-wider transition-colors hover:bg-accent hover:text-foreground';

export interface SidebarProps {
  nav: SidebarNavItem[];
  actions: SidebarAction[];
  settings: Omit<SidebarNavItem, 'icon'>;
  user: { email: string } | null;
  isLoggingOut: boolean;
  onLogout: () => void;
  /** The session list slot (the tutor chat list plugs in here); receives the search query. */
  renderSessions?: (query: string) => ReactNode;
}

export function Sidebar({ nav, actions, settings, user, isLoggingOut, onLogout, renderSessions }: SidebarProps) {
  const { open, toggle } = useSidebar();
  const t = useT();
  const [query, setQuery] = useState('');
  const sessions = renderSessions?.(query);

  return (
    <aside
      data-testid="sidebar"
      className={cn('shrink-0 overflow-hidden transition-[width] duration-200', open ? 'w-72' : 'w-0')}
      aria-hidden={!open}
      {...(open ? {} : { inert: "" })}
    >
      <div className="flex h-full w-72 flex-col border-r bg-background">
        <div className="flex items-center justify-between px-4 py-3">
          <Hint label={t.nav.home} side="right">
            <Link
              to="/"
              aria-label={t.nav.home}
              className="flex size-9 shrink-0 items-center justify-center rounded-md transition-colors hover:bg-accent hover:text-accent-foreground"
            >
              <TailorMark className="size-6" />
            </Link>
          </Hint>
          <Hint label={t.nav.closeSidebar}>
            <Button variant="ghost" size="icon" aria-label={t.nav.closeSidebar} onClick={toggle}>
              <PanelLeftCloseIcon className="size-4" />
            </Button>
          </Hint>
        </div>

        <nav aria-label={t.nav.mainNavLabel} className="space-y-0.5 px-3 pb-2">
          {nav.map(({ to, label, icon: Icon, active }) => (
            <NavLink
              key={to}
              to={to}
              aria-current={active ? 'page' : undefined}
              className={cn(ROW, active ? 'bg-accent text-foreground' : 'text-muted-foreground')}
            >
              <Icon className="size-3 shrink-0" aria-hidden="true" />
              <span className="min-w-0 truncate">{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="space-y-0.5 px-3 pb-2">
          {actions.map(({ to, label, icon: Icon = PlusIcon }) => (
            <Link key={to} to={to} className={cn(ROW, 'text-muted-foreground')}>
              <Icon className="size-3 shrink-0" aria-hidden="true" />
              <span className="min-w-0 truncate">{label}</span>
            </Link>
          ))}
        </div>

        <div className="mx-3 mb-2 flex items-center gap-2">
          <span className="text-xs uppercase tracking-widest text-muted-foreground/70">{t.nav.sessions}</span>
          <span className="relative flex-1">
            <Input
              data-testid="session-search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={t.nav.searchPlaceholder}
              aria-label={t.nav.searchSessions}
              className="h-6 rounded-sm border-border bg-background pl-6 text-xs placeholder:text-muted-foreground/60"
            />
            <SearchIcon className="pointer-events-none absolute left-1.5 top-1/2 size-3 -translate-y-1/2 text-muted-foreground/70" />
          </span>
        </div>

        <OverlayScrollArea data-testid="session-list" className="flex flex-col">
          {sessions ?? (
            <div className="px-4 py-4 text-xs text-muted-foreground">
              {query.trim() ? t.nav.noSessionMatch : t.nav.noSessions}
            </div>
          )}
        </OverlayScrollArea>

        <div className="space-y-2 px-3 pb-3 pt-1">
          <NavLink
            to={settings.to}
            data-testid="settings-entry"
            aria-current={settings.active ? 'page' : undefined}
            className={cn(ROW, 'w-auto', settings.active ? 'bg-accent text-foreground' : 'text-muted-foreground')}
          >
            <SettingsIcon className="size-3" aria-hidden="true" />
            {settings.label}
          </NavLink>
          <div className="flex items-center justify-between gap-2 px-2">
            <span className="text-xs text-muted-foreground">{t.languageSwitch.groupLabel}</span>
            <LanguageSwitch />
          </div>
          {user ? (
            <div className="flex items-center justify-between gap-2 px-2">
              <p className="min-w-0 truncate text-xs text-muted-foreground">{user.email}</p>
              <button
                type="button"
                disabled={isLoggingOut}
                onClick={onLogout}
                className="inline-flex shrink-0 items-center gap-1.5 rounded-md px-2 py-1 text-xs text-muted-foreground transition-colors hover:bg-accent hover:text-foreground disabled:opacity-50"
              >
                <LogOut className="size-3" aria-hidden="true" />
                <span>{isLoggingOut ? t.nav.signingOut : t.nav.signOut}</span>
              </button>
            </div>
          ) : null}
        </div>
      </div>
    </aside>
  );
}
