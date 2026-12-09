// Derived from LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness) components/sidebar.tsx (SessionRow); see NOTICE.md.
// The session list that plugs into the shell Sidebar renderSessions slot.
import { useMemo, useState } from 'react';
import { Trash2Icon } from 'lucide-react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { useTutorChats } from '../TutorChatsContext';
import { timeAgo } from '../time-ago';
import type { Chat } from '../api';
import { DeleteChatDialog } from './DeleteChatDialog';

export function TutorSessions({ query }: { query: string }) {
  const t = useT();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const { chats, status, errorMessage, refresh, remove, waiting } = useTutorChats();
  const [toDelete, setToDelete] = useState<Chat | null>(null);
  const activeId = /^\/tutor\/([^/]+)/.exec(pathname)?.[1];

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    const sorted = [...chats].sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
    return q ? sorted.filter((c) => c.title.toLowerCase().includes(q)) : sorted;
  }, [chats, query]);

  if (status === 'error') {
    return (
      <div role="alert" className="space-y-2 px-4 py-4 text-xs text-destructive">
        <p>{errorMessage}</p>
        <button type="button" onClick={() => void refresh()} className="text-foreground underline underline-offset-2">
          {t.common.retry}
        </button>
      </div>
    );
  }
  if (status === 'loading' && chats.length === 0) {
    return (
      <div role="status" className="px-4 py-4 text-xs text-muted-foreground">
        {t.tutor.loadingChats}
      </div>
    );
  }
  if (shown.length === 0) {
    return (
      <div className="px-4 py-4 text-xs text-muted-foreground">{query.trim() ? t.nav.noSessionMatch : t.nav.noSessions}</div>
    );
  }

  return (
    <>
      <ul aria-label={t.tutor.chatsListLabel}>
        {shown.map((chat) => {
          const active = chat.id === activeId;
          const meta = waiting.has(chat.id)
            ? `${t.tutor.waitingForAnswer} · ${timeAgo(chat.updatedAt, t)}`
            : timeAgo(chat.updatedAt, t);
          return (
            <li key={chat.id} className="group/row relative">
              <button
                type="button"
                data-testid="session-row"
                data-session-id={chat.id}
                aria-current={active ? 'page' : undefined}
                onClick={() => navigate(`/tutor/${chat.id}`)}
                onContextMenu={(e) => {
                  e.preventDefault();
                  setToDelete(chat);
                }}
                className={cn('relative flex w-full items-center gap-2 py-2 pr-9 pl-3 text-left hover:bg-accent', active && 'bg-accent')}
              >
                <span className="min-w-0 flex-1">
                  <span className="block truncate font-prose font-normal text-(length:--lh-prose-size)">{chat.title}</span>
                  <span className="block text-xs text-muted-foreground">{meta}</span>
                </span>
              </button>
              <button
                type="button"
                aria-label={`${t.tutor.deleteChat}: ${chat.title}`}
                onClick={() => setToDelete(chat)}
                className="absolute top-1/2 right-2 flex size-6 -translate-y-1/2 items-center justify-center rounded-md text-muted-foreground/70 opacity-0 transition-opacity hover:bg-background hover:text-destructive focus-visible:opacity-100 group-hover/row:opacity-100"
              >
                <Trash2Icon className="size-3.5" />
              </button>
            </li>
          );
        })}
      </ul>
      <DeleteChatDialog
        chat={toDelete}
        onClose={() => setToDelete(null)}
        onConfirm={async (id) => {
          await remove(id);
          if (activeId === id) navigate('/tutor', { replace: true });
        }}
      />
    </>
  );
}
