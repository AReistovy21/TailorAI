import { useCallback, useEffect, useRef, useState } from 'react';
import { BookOpen, Search } from 'lucide-react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { MarkdownView } from '@/components/ui/MarkdownView';
import { AI_MODEL_SUGGESTIONS, getAiSettings, type AiProvider } from '@/features/settings/aiApi';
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
  type ModelChoice,
  type QuestionAnswer,
  type SendTutorMessagePayload,
  type TutorQuestion,
} from '../api';
import { QuestionCard } from './QuestionCard';
import { TutorComposer } from './TutorComposer';
import { TutorSidebar } from './TutorSidebar';

const MODEL_STORAGE_KEY = 'tailorai.tutor.model';

function readStoredModel(): ModelChoice | null {
  try {
    const raw = localStorage.getItem(MODEL_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<ModelChoice>;
    if (
      (parsed.provider === 'anthropic' ||
        parsed.provider === 'gemini' ||
        parsed.provider === 'claude_code') &&
      typeof parsed.model === 'string' &&
      parsed.model.trim().length > 0
    ) {
      return { provider: parsed.provider, model: parsed.model };
    }
    return null;
  } catch {
    return null;
  }
}

export function TutorPage() {
  const { chatId } = useParams<{ chatId?: string }>();
  const navigate = useNavigate();
  const t = useT();

  const chatsQuery = useLabQuery(
    useCallback(() => listChats(30, 0), []),
    t.errors.forbidden,
    t.tutor.loadChatsError,
  );

  const aiSettingsQuery = useLabQuery(
    getAiSettings,
    t.errors.forbidden,
    t.settings.ai.loadError,
  );

  const [chats, setChats] = useState<Chat[]>([]);
  useEffect(() => {
    if (chatsQuery.data) {
      setChats(chatsQuery.data.items);
    }
  }, [chatsQuery.data]);

  const [selectedModel, setSelectedModel] = useState<ModelChoice | null>(() => readStoredModel());
  const configuredProviders: AiProvider[] = aiSettingsQuery.data?.configured ?? [];

  useEffect(() => {
    const data = aiSettingsQuery.data;
    if (!data) return;
    setSelectedModel((prev) => {
      if (prev && data.configured.includes(prev.provider)) {
        return prev;
      }
      if (data.provider && data.configured.includes(data.provider)) {
        return {
          provider: data.provider,
          model: data.model ?? AI_MODEL_SUGGESTIONS[data.provider][0] ?? '',
        };
      }
      const first = data.configured[0];
      if (!first) return null;
      return { provider: first, model: AI_MODEL_SUGGESTIONS[first][0] ?? '' };
    });
  }, [aiSettingsQuery.data]);

  const handleModelChange = useCallback((next: ModelChoice) => {
    setSelectedModel(next);
    try {
      localStorage.setItem(MODEL_STORAGE_KEY, JSON.stringify(next));
    } catch {
      // Ignore storage quota/access errors.
    }
  }, []);

  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [activeChat, setActiveChat] = useState<ChatDetail | null>(null);
  const [chatLoadState, setChatLoadState] = useState<
    'idle' | 'loading' | 'ready' | 'not_found' | 'error'
  >('idle');
  const [chatLoadError, setChatLoadError] = useState<string | null>(null);

  const [isCreating, setIsCreating] = useState(false);
  const [prompt, setPrompt] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamingContent, setStreamingContent] = useState('');
  const [streamingCitations, setStreamingCitations] = useState<Citation[]>([]);
  const [streamingQuestion, setStreamingQuestion] = useState<TutorQuestion | null>(null);
  const [isSearchingNotes, setIsSearchingNotes] = useState(false);
  const [totalTokens, setTotalTokens] = useState(0);
  const [streamError, setStreamError] = useState<string | null>(null);
  const [aiNotConfigured, setAiNotConfigured] = useState(false);

  const abortControllerRef = useRef<AbortController | null>(null);

  const loadChat = useCallback(
    async (id: string) => {
      setChatLoadState('loading');
      setChatLoadError(null);
      setStreamError(null);
      setAiNotConfigured(false);
      setTotalTokens(0);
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
    try {
      await deleteChat(id);
      setChats((prev) => prev.filter((c) => c.id !== id));
      if (chatId === id) {
        navigate('/tutor', { replace: true });
      }
    } catch (error) {
      setStreamError(mapDomainErrorMessage(error, t, t.tutor.loadChatsError));
    }
  };

  const runTurn = async (payload: SendTutorMessagePayload, optimisticUserText?: string) => {
    if (!chatId || isStreaming) return;

    setStreamError(null);
    setAiNotConfigured(false);
    setIsStreaming(true);
    setIsSearchingNotes(false);
    setStreamingContent('');
    setStreamingCitations([]);
    setStreamingQuestion(null);

    if (optimisticUserText) {
      const tempUserMsg: Message = {
        id: `temp-user-${Date.now()}`,
        role: 'user',
        content: optimisticUserText,
        citations: [],
        question: null,
        createdAt: new Date().toISOString(),
      };
      setActiveChat((prev) =>
        prev ? { ...prev, messages: [...prev.messages, tempUserMsg] } : prev,
      );
    }

    const controller = new AbortController();
    abortControllerRef.current = controller;

    let accumulatedText = '';
    const accumulatedCitations: Citation[] = [];
    let accumulatedQuestion: TutorQuestion | null = null;

    const fullPayload: SendTutorMessagePayload = {
      ...payload,
      ...(selectedModel && selectedModel.model.trim()
        ? { model: { provider: selectedModel.provider, model: selectedModel.model.trim() } }
        : {}),
    };

    try {
      await sendTutorMessage(
        chatId,
        fullPayload,
        {
          onText: (delta) => {
            setIsSearchingNotes(false);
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
          onQuestion: (q) => {
            setIsSearchingNotes(false);
            accumulatedQuestion = {
              id: q.questionId,
              prompt: q.prompt,
              options: q.options,
              answer: null,
            };
            setStreamingQuestion(accumulatedQuestion);
          },
          onUsage: (usage) => {
            setTotalTokens((prev) => prev + usage.inputTokens + usage.outputTokens);
          },
          onDone: (messageId) => {
            const assistantMsg: Message = {
              id: messageId,
              role: 'assistant',
              content: accumulatedText,
              citations: [...accumulatedCitations],
              question: accumulatedQuestion,
              createdAt: new Date().toISOString(),
            };
            setActiveChat((prev) =>
              prev ? { ...prev, messages: [...prev.messages, assistantMsg] } : prev,
            );
            setStreamingContent('');
            setStreamingCitations([]);
            setStreamingQuestion(null);
            setIsSearchingNotes(false);
          },
          onError: (err) => {
            setStreamError(mapErrorCodeMessage(err.code, t, err.message || t.tutor.streamError));
            setIsSearchingNotes(false);
          },
        },
        controller.signal,
      );
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') {
        setStreamingContent('');
        setStreamingCitations([]);
        setStreamingQuestion(null);
        setIsSearchingNotes(false);
        return;
      }
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      if (
        error instanceof ApiError &&
        (error.code === 'ai_not_configured' || error.code === 'ai_provider_not_configured')
      ) {
        setAiNotConfigured(true);
      } else {
        setStreamError(mapDomainErrorMessage(error, t, t.tutor.streamError));
      }
    } finally {
      abortControllerRef.current = null;
      setIsStreaming(false);
    }
  };

  const handleSendText = () => {
    const content = prompt.trim();
    if (!content) return;
    setPrompt('');
    void runTurn({ content }, content);
  };

  const handleSubmitAnswer = async (answer: QuestionAnswer) => {
    setActiveChat((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        messages: prev.messages.map((m) =>
          m.question && m.question.id === answer.questionId
            ? { ...m, question: { ...m.question, answer } }
            : m,
        ),
      };
    });
    await runTurn({ answer });
  };

  const handleStopStreaming = () => {
    abortControllerRef.current?.abort();
  };

  return (
    <section aria-label={t.tutor.heading} className="space-y-4">
      <div
        className={`grid grid-cols-1 gap-4 ${
          sidebarCollapsed
            ? 'lg:grid-cols-[56px_minmax(0,1fr)]'
            : 'lg:grid-cols-[260px_minmax(0,1fr)]'
        }`}
      >
        <TutorSidebar
          chats={chats}
          activeChatId={chatId}
          isLoading={chatsQuery.status === 'loading' && chatsQuery.data === null}
          error={chatsQuery.status === 'error' ? chatsQuery.errorMessage : null}
          onRetry={() => void chatsQuery.refresh()}
          isCreating={isCreating}
          onNewChat={() => void handleNewChat()}
          onDeleteChat={handleDeleteChat}
          collapsed={sidebarCollapsed}
          onToggleCollapse={() => setSidebarCollapsed((c) => !c)}
        />

        <div className="flex min-h-[540px] flex-col rounded-panel border border-border bg-page lg:h-[calc(100vh-4.5rem)]">
          {!chatId ? (
            <div className="flex flex-1 flex-col items-center justify-center gap-3 p-8 text-center">
              <h1 className="font-serif text-2xl font-normal text-ink">{t.tutor.heading}</h1>
              <p className="max-w-md text-[13.5px] text-muted-foreground">{t.tutor.selectChatPrompt}</p>
            </div>
          ) : chatLoadState === 'loading' ? (
            <div className="flex flex-1 items-center justify-center p-8">
              <p role="status" className="text-[13px] text-muted-foreground">
                {t.tutor.loadingChat}
              </p>
            </div>
          ) : chatLoadState === 'not_found' ? (
            <div className="flex flex-1 items-center justify-center p-8">
              <p className="text-[13px] text-muted-foreground">{t.tutor.notFoundChat}</p>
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
              <div className="min-h-0 flex-1 overflow-y-auto px-5 py-6 sm:px-8">
                <div className="mx-auto max-w-3xl space-y-6">
                  {activeChat ? (
                    <header className="border-b border-border pb-4">
                      <h1 className="font-serif text-2xl sm:text-3xl font-normal tracking-tight text-ink text-pretty">
                        {activeChat.title}
                      </h1>
                    </header>
                  ) : null}

                  {activeChat && activeChat.messages.length === 0 && !isStreaming ? (
                    <p className="text-[13.5px] text-muted-foreground">{t.tutor.emptyMessages}</p>
                  ) : null}

                  {activeChat?.messages.map((msg) => (
                    <article
                      key={msg.id}
                      className={
                        msg.role === 'user'
                          ? 'ml-auto max-w-[85%] rounded-xl border border-borderRaised bg-surface px-4 py-3 space-y-2'
                          : 'space-y-3'
                      }
                    >
                      {msg.role === 'user' ? (
                        <p className="text-[11px] font-semibold text-muted-foreground">{t.tutor.youLabel}</p>
                      ) : null}

                      {msg.content ? <MarkdownView content={msg.content} /> : null}

                      {msg.question ? (
                        <QuestionCard
                          question={msg.question}
                          disabled={isStreaming}
                          onSubmitAnswer={handleSubmitAnswer}
                        />
                      ) : null}

                      {msg.citations.length > 0 ? (
                        <div className="flex flex-wrap items-center gap-2 pt-1">
                          <span className="text-[11px] text-muted-foreground">{t.tutor.citationsLabel}:</span>
                          {msg.citations.map((cit) => (
                            <Link
                              key={cit.noteId}
                              to={`/notes/${cit.noteId}`}
                              className="inline-flex items-center gap-1 rounded-full border border-ring/40 bg-accent px-2.5 py-0.5 text-[11.5px] font-medium text-foreground hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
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
                    <article aria-live="polite" className="space-y-3">
                      {isSearchingNotes ? (
                        <p className="inline-flex items-center gap-1.5 text-[12.5px] text-foreground">
                          <Search className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>{t.tutor.searchingNotes}</span>
                        </p>
                      ) : null}
                      {streamingContent ? <MarkdownView content={streamingContent} /> : null}
                      {streamingQuestion ? (
                        <QuestionCard
                          question={streamingQuestion}
                          disabled={isStreaming}
                          onSubmitAnswer={handleSubmitAnswer}
                        />
                      ) : null}
                      {streamingCitations.length > 0 ? (
                        <div className="flex flex-wrap items-center gap-2 pt-1">
                          <span className="text-[11px] text-muted-foreground">{t.tutor.citationsLabel}:</span>
                          {streamingCitations.map((cit) => (
                            <Link
                              key={cit.noteId}
                              to={`/notes/${cit.noteId}`}
                              className="inline-flex items-center gap-1 rounded-full border border-ring/40 bg-accent px-2.5 py-0.5 text-[11.5px] font-medium text-foreground hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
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
                        className="font-semibold text-foreground underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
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
              </div>

              <div className="mx-auto w-full max-w-3xl">
                <TutorComposer
                  prompt={prompt}
                  onPromptChange={setPrompt}
                  onSend={handleSendText}
                  isStreaming={isStreaming}
                  onStopStreaming={handleStopStreaming}
                  configuredProviders={configuredProviders}
                  selectedModel={selectedModel}
                  onModelChange={handleModelChange}
                  totalTokens={totalTokens}
                />
              </div>
            </>
          )}
        </div>
      </div>
    </section>
  );
}
