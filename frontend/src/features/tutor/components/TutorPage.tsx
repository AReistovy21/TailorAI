import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { BookOpen, MessageSquarePlus, Search, Send, Trash2 } from 'lucide-react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { MarkdownView } from '@/components/ui/MarkdownView';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, mapErrorCodeMessage, useT } from '@/lib/i18n';
import { useLabQuery } from '@/lib/useLabQuery';
import {
  createChat,
  deleteChat,
  getChat,
  listChats,
  sendTutorMessage,
  type Chat,
  type ChatDetail,
  type Citation,
  type Message,
} from '../api';

export function TutorPage() {
  const { chatId } = useParams<{ chatId?: string }>();
  const navigate = useNavigate();
  const t = useT();

  const chatsQuery = useLabQuery(
    useCallback(() => listChats(30, 0), []),
    t.errors.forbidden,
    t.tutor.loadChatsError,
  );

  const [chats, setChats] = useState<Chat[]>([]);
  useEffect(() => {
    if (chatsQuery.data) {
      setChats(chatsQuery.data.items);
    }
  }, [chatsQuery.data]);

  const [activeChat, setActiveChat] = useState<ChatDetail | null>(null);
  const [chatLoadState, setChatLoadState] = useState<'idle' | 'loading' | 'ready' | 'not_found' | 'error'>('idle');
  const [chatLoadError, setChatLoadError] = useState<string | null>(null);

  const [isCreating, setIsCreating] = useState(false);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const [prompt, setPrompt] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamingContent, setStreamingContent] = useState('');
  const [streamingCitations, setStreamingCitations] = useState<Citation[]>([]);
  const [isSearchingNotes, setIsSearchingNotes] = useState(false);
  const [streamError, setStreamError] = useState<string | null>(null);
  const [aiNotConfigured, setAiNotConfigured] = useState(false);

  const loadChat = useCallback(
    async (id: string) => {
      setChatLoadState('loading');
      setChatLoadError(null);
      setStreamError(null);
      setAiNotConfigured(false);
      try {
        const detail = await getChat(id);
        setActiveChat(detail);
        setChatLoadState('ready');
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true });
          return;
        }
        if (error instanceof ApiError && error.status === 404) {
          setChatLoadState('not_found');
          return;
        }
        setChatLoadError(mapDomainErrorMessage(error, t, t.tutor.loadChatError));
        setChatLoadState('error');
      }
    },
    [navigate, t],
  );

  useEffect(() => {
    if (!chatId) {
      setActiveChat(null);
      setChatLoadState('idle');
      return;
    }
    void loadChat(chatId);
  }, [chatId, loadChat]);

  const handleNewChat = async () => {
    setIsCreating(true);
    setStreamError(null);
    setAiNotConfigured(false);
    try {
      const created = await createChat();
      setChats((prev) => [created, ...prev]);
      navigate(`/tutor/${created.id}`);
    } catch (error) {
      setStreamError(mapDomainErrorMessage(error, t, t.tutor.loadChatsError));
    } finally {
      setIsCreating(false);
    }
  };

  const handleDeleteChat = async (id: string) => {
    setIsDeleting(true);
    try {
      await deleteChat(id);
      setChats((prev) => prev.filter((c) => c.id !== id));
      setConfirmDeleteId(null);
      if (chatId === id) {
        navigate('/tutor', { replace: true });
      }
    } catch (error) {
      setStreamError(mapDomainErrorMessage(error, t, t.tutor.loadChatsError));
    } finally {
      setIsDeleting(false);
    }
  };

  const handleSend = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const content = prompt.trim();
    if (!chatId || !content || isStreaming) return;

    setStreamError(null);
    setAiNotConfigured(false);
    setIsStreaming(true);
    setIsSearchingNotes(false);
    setStreamingContent('');
    setStreamingCitations([]);

    const tempUserMsg: Message = {
      id: `temp-user-${Date.now()}`,
      role: 'user',
      content,
      citations: [],
      createdAt: new Date().toISOString(),
    };

    setActiveChat((prev) =>
      prev ? { ...prev, messages: [...prev.messages, tempUserMsg] } : prev,
    );
    setPrompt('');

    let accumulatedText = '';
    const accumulatedCitations: Citation[] = [];

    try {
      await sendTutorMessage(chatId, content, {
        onText: (delta) => {
          accumulatedText += delta;
          setStreamingContent(accumulatedText);
        },
        onTool: () => {
          setIsSearchingNotes(true);
        },
        onCitation: (citation) => {
          if (!accumulatedCitations.some((c) => c.noteId === citation.noteId)) {
            accumulatedCitations.push(citation);
            setStreamingCitations([...accumulatedCitations]);
          }
        },
        onDone: (messageId) => {
          const assistantMsg: Message = {
            id: messageId,
            role: 'assistant',
            content: accumulatedText,
            citations: [...accumulatedCitations],
            createdAt: new Date().toISOString(),
          };
          setActiveChat((prev) =>
            prev ? { ...prev, messages: [...prev.messages, assistantMsg] } : prev,
          );
          setStreamingContent('');
          setStreamingCitations([]);
          setIsSearchingNotes(false);
        },
        onError: (err) => {
          setStreamError(mapErrorCodeMessage(err.code, t, err.message || t.tutor.streamError));
          setIsSearchingNotes(false);
        },
      });
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      if (error instanceof ApiError && error.code === 'ai_not_configured') {
        setAiNotConfigured(true);
      } else {
        setStreamError(mapDomainErrorMessage(error, t, t.tutor.streamError));
      }
    } finally {
      setIsStreaming(false);
    }
  };

  return (
    <section aria-labelledby="tutor-heading" className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <h1 id="tutor-heading" className="text-xl font-semibold text-ink">
            {t.tutor.heading}
          </h1>
          <p className="text-[13px] text-muted">{t.tutor.subtitle}</p>
        </div>

        <button
          type="button"
          disabled={isCreating}
          onClick={() => void handleNewChat()}
          className="inline-flex items-center gap-1.5 rounded-control bg-accent px-3.5 py-2 text-[13px] font-semibold text-page transition-colors hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
        >
          <MessageSquarePlus className="h-4 w-4" aria-hidden="true" />
          <span>{isCreating ? t.tutor.creatingChat : t.tutor.newChat}</span>
        </button>
      </header>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-[260px_minmax(0,1fr)]">
        <aside
          aria-label={t.tutor.chatsListLabel}
          className="rounded-panel border border-border bg-surface p-3 space-y-2 self-start"
        >
          {chatsQuery.status === 'loading' && chatsQuery.data === null ? (
            <p role="status" className="px-2 py-3 text-[13px] text-muted">
              {t.tutor.loadingChats}
            </p>
          ) : chatsQuery.status === 'error' ? (
            <div role="alert" className="p-2 space-y-2 text-[13px] text-danger">
              <p>{chatsQuery.errorMessage}</p>
              <button
                type="button"
                onClick={() => void chatsQuery.refresh()}
                className="rounded-control border border-borderRaised bg-raised px-2.5 py-1 text-xs text-ink"
              >
                {t.common.retry}
              </button>
            </div>
          ) : chats.length === 0 ? (
            <p className="px-2 py-3 text-[13px] text-muted">{t.tutor.emptyChats}</p>
          ) : (
            <ul className="space-y-1">
              {chats.map((chat) => {
                const active = chat.id === chatId;
                return (
                  <li key={chat.id} className="space-y-1">
                    <div className="flex items-center gap-1">
                      <Link
                        to={`/tutor/${chat.id}`}
                        aria-current={active ? 'page' : undefined}
                        className={`min-w-0 flex-1 truncate rounded-control px-2.5 py-2 text-[13px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                          active
                            ? 'bg-raised text-ink'
                            : 'text-muted hover:bg-elevated hover:text-ink'
                        }`}
                      >
                        {chat.title}
                      </Link>
                      <button
                        type="button"
                        aria-label={`${t.tutor.deleteChat} ${chat.title}`}
                        onClick={() => setConfirmDeleteId(chat.id)}
                        className="rounded p-1.5 text-muted hover:text-danger focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </div>
                    {confirmDeleteId === chat.id ? (
                      <div className="flex items-center gap-1.5 px-2 pb-1">
                        <button
                          type="button"
                          disabled={isDeleting}
                          onClick={() => void handleDeleteChat(chat.id)}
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
        </aside>

        <div className="flex min-h-[460px] flex-col rounded-panel border border-border bg-surface">
          {!chatId ? (
            <div className="flex flex-1 items-center justify-center p-8 text-center">
              <p className="text-[13.5px] text-muted">{t.tutor.selectChatPrompt}</p>
            </div>
          ) : chatLoadState === 'loading' ? (
            <div className="flex flex-1 items-center justify-center p-8">
              <p role="status" className="text-[13px] text-muted">
                {t.tutor.loadingChat}
              </p>
            </div>
          ) : chatLoadState === 'not_found' ? (
            <div className="flex flex-1 items-center justify-center p-8">
              <p className="text-[13px] text-muted">{t.tutor.notFoundChat}</p>
            </div>
          ) : chatLoadState === 'error' ? (
            <div role="alert" className="flex flex-1 flex-col items-center justify-center gap-3 p-8">
              <p className="text-[13px] text-danger">{chatLoadError}</p>
              <button
                type="button"
                onClick={() => void loadChat(chatId)}
                className="rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-[13px] text-ink"
              >
                {t.common.retry}
              </button>
            </div>
          ) : (
            <>
              <div className="flex-1 space-y-4 overflow-y-auto p-5">
                {activeChat && activeChat.messages.length === 0 && !isStreaming ? (
                  <p className="text-[13px] text-muted">{t.tutor.emptyMessages}</p>
                ) : null}

                {activeChat?.messages.map((msg) => (
                  <article
                    key={msg.id}
                    className={`rounded-field border p-4 space-y-2 ${
                      msg.role === 'user'
                        ? 'border-borderRaised bg-elevated'
                        : 'border-border bg-page'
                    }`}
                  >
                    <p className="text-[11.5px] font-semibold text-muted">
                      {msg.role === 'user' ? t.tutor.youLabel : t.tutor.assistantLabel}
                    </p>
                    <MarkdownView content={msg.content} />
                    {msg.citations.length > 0 ? (
                      <div className="flex flex-wrap items-center gap-2 pt-1">
                        <span className="text-[11px] text-muted">{t.tutor.citationsLabel}:</span>
                        {msg.citations.map((cit) => (
                          <Link
                            key={cit.noteId}
                            to={`/notes/${cit.noteId}`}
                            className="inline-flex items-center gap-1 rounded-full border border-accent/40 bg-accent/10 px-2.5 py-0.5 text-[11.5px] font-medium text-accent hover:bg-accent/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                          >
                            <BookOpen className="h-3 w-3" aria-hidden="true" />
                            <span>{cit.title}</span>
                          </Link>
                        ))}
                      </div>
                    ) : null}
                  </article>
                ))}

                {isStreaming ? (
                  <article
                    aria-live="polite"
                    className="rounded-field border border-border bg-page p-4 space-y-2"
                  >
                    <p className="text-[11.5px] font-semibold text-muted">
                      {t.tutor.assistantLabel}
                    </p>
                    {isSearchingNotes ? (
                      <p className="inline-flex items-center gap-1.5 text-[12.5px] text-accent">
                        <Search className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>{t.tutor.searchingNotes}</span>
                      </p>
                    ) : null}
                    {streamingContent ? <MarkdownView content={streamingContent} /> : null}
                    {streamingCitations.length > 0 ? (
                      <div className="flex flex-wrap items-center gap-2 pt-1">
                        <span className="text-[11px] text-muted">{t.tutor.citationsLabel}:</span>
                        {streamingCitations.map((cit) => (
                          <Link
                            key={cit.noteId}
                            to={`/notes/${cit.noteId}`}
                            className="inline-flex items-center gap-1 rounded-full border border-accent/40 bg-accent/10 px-2.5 py-0.5 text-[11.5px] font-medium text-accent hover:bg-accent/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                          >
                            <BookOpen className="h-3 w-3" aria-hidden="true" />
                            <span>{cit.title}</span>
                          </Link>
                        ))}
                      </div>
                    ) : null}
                  </article>
                ) : null}

                {aiNotConfigured ? (
                  <div
                    role="alert"
                    className="rounded-field border border-warn/50 bg-elevated p-3.5 text-[13px] text-ink space-x-2"
                  >
                    <span>{t.tutor.aiNotConfiguredPrefix}</span>
                    <Link
                      to="/settings"
                      className="font-semibold text-accent underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                    >
                      {t.tutor.aiNotConfiguredLink}
                    </Link>
                  </div>
                ) : null}

                {streamError ? (
                  <p role="alert" className="text-[13px] text-danger">
                    {streamError}
                  </p>
                ) : null}
              </div>

              <form
                onSubmit={(e) => void handleSend(e)}
                className="border-t border-border p-4 space-y-2"
                noValidate
              >
                <label htmlFor="tutor-message-input" className="sr-only">
                  {t.tutor.inputLabel}
                </label>
                <div className="flex items-end gap-2">
                  <textarea
                    id="tutor-message-input"
                    name="content"
                    rows={2}
                    value={prompt}
                    onChange={(e) => setPrompt(e.target.value)}
                    placeholder={t.tutor.inputPlaceholder}
                    className="min-h-[44px] flex-1 resize-y rounded-control border border-borderRaised bg-elevated px-3 py-2 text-[13.5px] text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  />
                  <button
                    type="submit"
                    disabled={isStreaming || !prompt.trim()}
                    className="inline-flex items-center gap-1.5 rounded-control bg-accent px-4 py-2.5 text-[13px] font-semibold text-page transition-colors hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
                  >
                    <Send className="h-4 w-4" aria-hidden="true" />
                    <span>{isStreaming ? t.tutor.sendingButton : t.tutor.sendButton}</span>
                  </button>
                </div>
              </form>
            </>
          )}
        </div>
      </div>
    </section>
  );
}
