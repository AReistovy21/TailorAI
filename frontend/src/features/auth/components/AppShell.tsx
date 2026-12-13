import { BookOpen, ClipboardCheck, Layers, MessageSquare, Mic, Network, UserCheck } from 'lucide-react';
import { useState } from 'react';
import { matchPath, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { Sidebar } from '@/components/shell/Sidebar';
import { SidebarProvider } from '@/components/shell/SidebarProvider';
import { TopBar } from '@/components/shell/TopBar';
import { TutorSessions } from '@/features/tutor/components/TutorSessions';
import { TutorChatsProvider, useTutorChats } from '@/features/tutor/TutorChatsContext';
import { useT } from '@/lib/i18n';
import { useShellTitle } from '@/lib/shellTitle';
import { useAuth } from '../useAuth';

/** The top bar title: the open tutor chat's name (serif), else the section name. */
function ShellTitle({ fallback }: { fallback: string }) {
  const { pathname } = useLocation();
  const { chats } = useTutorChats();
  const chatId = matchPath('/tutor/:chatId', pathname)?.params.chatId;
  const title = chatId ? chats.find((c) => c.id === chatId)?.title : undefined;
  const custom = useShellTitle();
  if ((pathname === '/files' || pathname === '/drive') && custom) return <span className="min-w-0 truncate font-title text-3xl tracking-tight">{custom}</span>;
  return <span className="min-w-0 truncate font-title text-3xl tracking-tight">{title || fallback}</span>;
}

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

  const path = location.pathname;
  const isNavActive = (to: string) => {
    if (to === '/files') return path === '/files' || path === '/drive';
    return path === to || path.startsWith(`${to}/`);
  };

  const entries = [
    { to: '/files', label: t.nav.notes, icon: BookOpen },
    { to: '/tutor', label: t.nav.tutor, icon: MessageSquare },
    { to: '/exams', label: t.nav.exams, icon: ClipboardCheck },
    { to: '/flashcards', label: t.nav.flashcards, icon: Layers },
    { to: '/podcast', label: t.nav.podcast, icon: Mic },
    { to: '/graph', label: t.nav.graph, icon: Network },
    ...(user?.isAdmin ? [{ to: '/approvals', label: t.nav.approvals, icon: UserCheck }] : []),
  ].map((item) => ({ ...item, active: isNavActive(item.to) }));

  const fullBleed = path === '/tutor' || path.startsWith('/tutor/');

  return (
    <TutorChatsProvider>
    <SidebarProvider>
      <div className="flex h-dvh bg-background text-foreground">
        <Sidebar
          nav={entries}
          actions={[
            { to: '/tutor', label: t.nav.newChat },
          ]}
          settings={{ to: '/settings', label: t.nav.settings, active: isNavActive('/settings') }}
          user={user}
          isLoggingOut={isLoggingOut}
          onLogout={() => void handleLogout()}
          renderSessions={(query) => <TutorSessions query={query} />}
        />
        <div className="flex min-w-0 flex-1 flex-col">
          <TopBar>
            <ShellTitle
              fallback={entries.find((e) => e.active)?.label ?? (isNavActive('/settings') ? t.nav.settings : t.common.appName)}
            />
          </TopBar>
          {fullBleed ? (
            <main className="relative min-h-0 flex-1 overflow-clip">
              <Outlet />
            </main>
          ) : (
            <main className="relative min-h-0 flex-1 overflow-y-auto px-4 py-7 sm:px-8 lg:px-10">
              <div className="mx-auto max-w-6xl">
                <Outlet />
              </div>
            </main>
          )}
        </div>
      </div>
    </SidebarProvider>
    </TutorChatsProvider>
  );
}
