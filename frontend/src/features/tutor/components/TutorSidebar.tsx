import { useMemo, useState } from 'react';
import { MessageSquarePlus, PanelLeftClose, PanelLeftOpen, Search, Trash2 } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useT } from '@/lib/i18n';
import type { TranslationDictionary } from '@/lib/i18n/it';
import type { Chat } from '../api';

function formatRelativeTime(isoDate: string, t: TranslationDictionary): string {
  const dateMs = Date.parse(isoDate);
  if (!Number.isFinite(dateMs)) return '';
  const diffSeconds = Math.max(0, Math.floor((Date.now() - dateMs) / 1000));
  if (diffSeconds < 60) return t.tutor.justNow;
  const diffMinutes = Math.floor(diffSeconds / 60);
  if (diffMinutes < 60) return `${diffMinutes}${t.tutor.minutesAgo}`;
  const diffHours = Math.floor(diffMinutes / 60);
  if (diffHours < 24) return `${diffHours}${t.tutor.hoursAgo}`;
  const diffDays = Math.floor(diffHours / 24);
  if (diffDays < 30) return `${diffDays}${t.tutor.daysAgo}`;
  return isoDate.slice(0, 10);
}

interface TutorSidebarProps {
  chats: Chat[];
  activeChatId?: string;
  isLoading: boolean;
  error: string | null;
  onRetry: () => void;
  isCreating: boolean;
  onNewChat: () => void;
  onDeleteChat: (id: string) => Promise<void>;
  collapsed: boolean;
  onToggleCollapse: () => void;
}

export function TutorSidebar({
  chats,
  activeChatId,
  isLoading,
  error,
  onRetry,
  isCreating,
  onNewChat,
  onDeleteChat,
  collapsed,
  onToggleCollapse,
}: TutorSidebarProps) {
  const t = useT();
  const [search, setSearch] = useState('');
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const filteredChats = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return chats;
    return chats.filter((c) => c.title.toLowerCase().includes(q));
  }, [chats, search]);

  const handleConfirmDelete = async (id: string) => {
    setIsDeleting(true);
    try {
      await onDeleteChat(id);
      setConfirmDeleteId(null);
    } finally {
      setIsDeleting(false);
    }
  };

  if (collapsed) {
    return (
      <aside
        aria-label={t.tutor.chatsListLabel}
        className="flex flex-row items-center gap-2 rounded-panel border border-border bg-sidebar p-2 lg:flex-col lg:self-start"
      >
        <button
          type="button"
          onClick={onToggleCollapse}
          aria-label={t.tutor.expandSidebar}
          title={t.tutor.expandSidebar}
          className="rounded-control p-2 text-muted-foreground transition-colors hover:bg-raised hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
        </button>
        <button
          type="button"
          disabled={isCreating}
          onClick={onNewChat}
          aria-label={t.tutor.newChat}
          title={t.tutor.newChat}
          className="rounded-control bg-primary p-2 text-primary-foreground transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
        >
          <MessageSquarePlus className="h-4 w-4" aria-hidden="true" />
        </button>
      </aside>
    );
  }

  return (
    <aside
      aria-label={t.tutor.chatsListLabel}
      className="flex flex-col rounded-panel border border-border bg-sidebar p-3 space-y-3 lg:h-[calc(100vh-4.5rem)]"
    >
      <div className="flex items-center gap-1.5">
        <button
          type="button"
          disabled={isCreating}
          onClick={onNewChat}
          className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-control bg-primary px-3 py-2 text-[12.5px] font-semibold text-primary-foreground transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
        >
          <MessageSquarePlus className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{isCreating ? t.tutor.creatingChat : t.tutor.newChat}</span>
        </button>
        <button
          type="button"
          onClick={onToggleCollapse}
          aria-label={t.tutor.collapseSidebar}
          title={t.tutor.collapseSidebar}
          className="rounded-control border border-border bg-surface p-2 text-muted-foreground transition-colors hover:bg-raised hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      <div className="relative">
        <Search
          className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-faint"
          aria-hidden="true"
        />
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder={t.tutor.searchChatsPlaceholder}
          aria-label={t.tutor.searchChatsPlaceholder}
          className="w-full rounded-control border border-border bg-surface py-1.5 pl-8 pr-2.5 text-[12.5px] text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        />
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto">
        {isLoading ? (
          <p role="status" className="px-2 py-3 text-[12.5px] text-muted-foreground">
            {t.tutor.loadingChats}
          </p>
        ) : error ? (
          <div role="alert" className="p-2 space-y-2 text-[12.5px] text-danger">
            <p>{error}</p>
            <button
              type="button"
              onClick={onRetry}
              className="rounded-control border border-borderRaised bg-raised px-2.5 py-1 text-xs text-ink"
            >
              {t.common.retry}
            </button>
          </div>
        ) : chats.length === 0 ? (
          <p className="px-2 py-3 text-[12.5px] text-muted-foreground">{t.tutor.emptyChats}</p>
        ) : filteredChats.length === 0 ? (
          <p className="px-2 py-3 text-[12.5px] text-muted-foreground">{t.tutor.noMatchingChats}</p>
        ) : (
          <ul className="space-y-1">
            {filteredChats.map((chat) => {
              const active = chat.id === activeChatId;
              return (
                <li key={chat.id} className="space-y-1">
                  <div
                    className={`group flex items-start gap-1 rounded-control px-2.5 py-2 transition-colors ${
                      active
                        ? 'border border-borderRaised bg-raised text-ink'
                        : 'border border-transparent text-muted-foreground hover:bg-surface hover:text-ink'
                    }`}
                  >
                    <Link
                      to={`/tutor/${chat.id}`}
                      aria-current={active ? 'page' : undefined}
                      className="min-w-0 flex-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded"
                    >
                      <span className="block truncate text-[13px] font-medium text-inherit">
                        {chat.title}
                      </span>
                      <span className="block text-[11px] text-faint tabular-nums">
                        {formatRelativeTime(chat.updatedAt, t)}
                      </span>
                    </Link>
                    <button
                      type="button"
                      aria-label={`${t.tutor.deleteChat} ${chat.title}`}
                      onClick={() => setConfirmDeleteId(chat.id)}
                      className="mt-0.5 rounded p-1 text-faint opacity-75 transition-colors hover:text-danger group-hover:opacity-100 focus-visible:opacity-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                  {confirmDeleteId === chat.id ? (
                    <div className="flex items-center gap-1.5 px-2 pb-1">
                      <button
                        type="button"
                        disabled={isDeleting}
                        onClick={() => void handleConfirmDelete(chat.id)}
                        className="rounded bg-danger px-2 py-1 text-[11px] font-semibold text-ink"
                      >
                        {t.tutor.confirmDeleteChat}
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirmDeleteId(null)}
                        className="rounded border border-borderRaised bg-raised px-2 py-1 text-[11px] text-ink"
                      >
                        {t.common.cancel}
                      </button>
                    </div>
                  ) : null}
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </aside>
  );
}
