import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { useNavigate } from 'react-router-dom';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { deleteChat, listChats, type Chat } from './api';

export type ChatsStatus = 'loading' | 'ready' | 'error';

interface TutorChatsValue {
  chats: Chat[];
  status: ChatsStatus;
  errorMessage: string | null;
  refresh: () => Promise<void>;
  remove: (id: string) => Promise<void>;
  /** Chats whose last assistant message holds an open question (the list endpoint does not say; the page reports it). */
  waiting: ReadonlySet<string>;
  setWaiting: (id: string, waiting: boolean) => void;
}

const Ctx = createContext<TutorChatsValue | null>(null);

/** The tutor chat list, shared by the sidebar session list, the top bar title and the Tutor page. */
export function TutorChatsProvider({ children }: { children: ReactNode }) {
  const navigate = useNavigate();
  const t = useT();
  const [chats, setChats] = useState<Chat[]>([]);
  const [status, setStatus] = useState<ChatsStatus>('loading');
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [waiting, setWaitingSet] = useState<ReadonlySet<string>>(new Set());

  const refresh = useCallback(async () => {
    try {
      const data = await listChats(100, 0);
      setChats(data.items);
      setErrorMessage(null);
      setStatus('ready');
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setErrorMessage(mapDomainErrorMessage(error, t, t.tutor.loadChatsError));
      setStatus('error');
    }
  }, [navigate, t]);

  useEffect(() => {
    void refresh();
    // Load once on mount: language changes must not refetch.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const remove = useCallback(async (id: string) => {
    await deleteChat(id);
    setChats((prev) => prev.filter((c) => c.id !== id));
  }, []);

  const setWaiting = useCallback((id: string, isWaiting: boolean) => {
    setWaitingSet((prev) => {
      if (prev.has(id) === isWaiting) return prev;
      const next = new Set(prev);
      if (isWaiting) next.add(id);
      else next.delete(id);
      return next;
    });
  }, []);

  const value = useMemo(
    () => ({ chats, status, errorMessage, refresh, remove, waiting, setWaiting }),
    [chats, status, errorMessage, refresh, remove, waiting, setWaiting],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useTutorChats(): TutorChatsValue {
  const value = useContext(Ctx);
  if (!value) throw new Error('useTutorChats must be used inside TutorChatsProvider');
  return value;
}
