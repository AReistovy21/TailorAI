// Derived from LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness) components/chat.tsx and new-session.tsx; see NOTICE.md.
// The Tutor workspace: a centered Markdown/LaTeX transcript, the dock at the bottom; the session list lives in the shell sidebar.
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { BookOpen } from 'lucide-react';
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { listAreas } from '@/features/study/api';
import { BrailleSpinner } from '@/components/shell/BrailleSpinner';
import { TutorMessage } from './TutorMessage';
import { EFFORT_PROVIDERS } from '@/features/settings/aiApi';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, mapErrorCodeMessage, useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import {
  createChat,
  getChat,
  sendTutorMessage,
  type ChatDetail,
  type Citation,
  type Message,
  type QuestionAnswer,
  cancelResearch,
  type ResearchPlan,
  type ResearchReport,
  type SendTutorMessagePayload,
  type TutorQuestion,
} from '../api';
import { useTutorModel } from '../hooks/useTutorModel';
import { useChatMode } from '../hooks/useChatMode';
import { useTutorChats } from '../TutorChatsContext';
import { AnsweredCard } from './AnsweredCard';
import { PlanChip } from './PlanChip';
import { PlanPanel } from './PlanPanel';
import { ReportChip } from './ReportChip';
import { ReportPanel } from './ReportPanel';
import { AppendToReportButton } from './AppendToReportButton';
import { ResearchProgress } from './ResearchProgress';
import { useResearchRun } from '../hooks/useResearchRun';
import { TutorDock } from './TutorDock';

const COLUMN = 'mx-auto w-full max-w-[48rem] px-6';

function CitationChips({ citations, label }: { citations: Citation[]; label: string }) {
  if (citations.length === 0) return null;
  return (
    <div className="flex flex-wrap items-center gap-1.5 pt-1 text-sm text-muted-foreground">
      <span>{label}:</span>
      {citations.map((cit) => (
        <Link
          key={cit.noteId}
          to={`/files?open=${cit.noteId}`}
          className="inline-flex max-w-[16em] items-center gap-1 rounded border bg-muted/50 px-1.5 py-0.5 align-middle text-sm text-foreground hover:bg-accent"
        >
          <BookOpen className="size-3.5 shrink-0" aria-hidden="true" />
          <span className="min-w-0 truncate">{cit.title}</span>
        </Link>
      ))}
    </div>
  );
}

function openQuestionOf(messages: Message[]): TutorQuestion | null {
  const last = messages[messages.length - 1];
  return last?.role === 'assistant' && last.question && last.question.answer === null ? last.question : null;
}

export function TutorPage() {
  const { chatId } = useParams<{ chatId?: string }>();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const areaId = searchParams.get('area');
  const [areaDraft, setAreaDraft] = useState<string | undefined>(undefined);
  const t = useT();
  const { refresh: refreshChats, setWaiting } = useTutorChats();
  const model = useTutorModel();
  const chatMode = useChatMode();

  const [activeChat, setActiveChat] = useState<ChatDetail | null>(null);
  const [loadState, setLoadState] = useState<'idle' | 'loading' | 'ready' | 'not_found' | 'error'>('idle');
  const [loadError, setLoadError] = useState<string | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamingContent, setStreamingContent] = useState('');
  const [streamingCitations, setStreamingCitations] = useState<Citation[]>([]);
  const [streamingQuestion, setStreamingQuestion] = useState<TutorQuestion | null>(null);
  const [streamingPlan, setStreamingPlan] = useState<ResearchPlan | null>(null);
  const [openPlanId, setOpenPlanId] = useState<string | null>(null);
  const [openReport, setOpenReport] = useState<ResearchReport | null>(null);
  const [reportVersion, setReportVersion] = useState(0);
  const [cancelling, setCancelling] = useState(false);
  const [isSearchingNotes, setIsSearchingNotes] = useState(false);
  const [totalTokens, setTotalTokens] = useState(0);
  const [streamError, setStreamError] = useState<string | null>(null);
  const [aiNotConfigured, setAiNotConfigured] = useState(false);

  const abortRef = useRef<AbortController | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const stickRef = useRef(true);
  const initialSentRef = useRef<string | null>(null);

  const syncPlan = useCallback((plan: ResearchPlan) => {
    setActiveChat((prev) =>
      prev ? { ...prev, messages: prev.messages.map((m) => (m.plan?.planId === plan.planId ? { ...m, plan } : m)) } : prev,
    );
    setStreamingPlan((cur) => (cur?.planId === plan.planId ? plan : cur));
  }, []);
  const markAppended = useCallback((messageId: string) => {
    setActiveChat((prev) => (prev ? { ...prev, messages: prev.messages.map((m) => (m.id === messageId ? { ...m, appended: true } : m)) } : prev));
    setReportVersion((v) => v + 1);
  }, []);
  const chatReport = activeChat ? ([...activeChat.messages].reverse().find((m) => m.report)?.report ?? null) : null;
  const lastIsReport = !!activeChat && activeChat.messages[activeChat.messages.length - 1]?.report != null;

  const runningPlan = activeChat?.messages.find((m) => m.plan?.status === 'running')?.plan ?? null;
  const run = useResearchRun(chatId, runningPlan, (plan) => {
    syncPlan(plan);
    // The report notice is a new message: reload the chat to show its chip.
    if (chatId && plan.status === 'done') void getChat(chatId).then(setActiveChat, () => undefined);
  });
  const cancelRun = async (plan: ResearchPlan) => {
    if (!chatId) return;
    setCancelling(true);
    try {
      syncPlan(await cancelResearch(chatId, plan.planId));
    } catch (error) {
      setStreamError(mapDomainErrorMessage(error, t, t.tutor.researchFailed));
    } finally {
      setCancelling(false);
    }
  };

  const loadChat = useCallback(
    async (id: string) => {
      setLoadState('loading');
      setLoadError(null);
      setStreamError(null);
      setAiNotConfigured(false);
      setTotalTokens(0);
      try {
        setActiveChat(await getChat(id));
        setLoadState('ready');
        stickRef.current = true;
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true });
          return;
        }
        if (error instanceof ApiError && error.status === 404) {
          setLoadState('not_found');
          return;
        }
        setLoadError(mapDomainErrorMessage(error, t, t.tutor.loadChatError));
        setLoadState('error');
      }
    },
    [navigate, t],
  );

  const runTurn = useCallback(
    async (id: string, payload: SendTutorMessagePayload, optimisticUserText?: string) => {
      if (abortRef.current) return;
      setStreamError(null);
      setAiNotConfigured(false);
      setIsStreaming(true);
      setIsSearchingNotes(false);
      setStreamingContent('');
      setStreamingCitations([]);
      setStreamingQuestion(null);
      setStreamingPlan(null);
      stickRef.current = true;

      if (optimisticUserText) {
        const temp: Message = {
          id: `temp-user-${Date.now()}`,
          role: 'user',
          content: optimisticUserText,
          citations: [],
          question: null,
          plan: null,
          report: null,
          followUp: false,
          appended: false,
          createdAt: new Date().toISOString(),
        };
        setActiveChat((prev) => (prev ? { ...prev, messages: [...prev.messages, temp] } : prev));
      }

      const controller = new AbortController();
      abortRef.current = controller;
      let text = '';
      const citations: Citation[] = [];
      let question: TutorQuestion | null = null;
      let plan: ResearchPlan | null = null;
      const chosen = model.selected;
      const fullPayload: SendTutorMessagePayload = {
        ...payload,
        ...(chosen && chosen.model.trim() ? { model: { provider: chosen.provider, model: chosen.model.trim() } } : {}),
        mode: chatMode.mode,
        ...(chosen && model.effort && EFFORT_PROVIDERS.includes(chosen.provider) ? { effort: model.effort } : {}),
      };

      try {
        await sendTutorMessage(
          id,
          fullPayload,
          {
            onText: (delta) => {
              setIsSearchingNotes(false);
              text += delta;
              setStreamingContent(text);
            },
            onTool: () => setIsSearchingNotes(true),
            onCitation: (c) => {
              if (!citations.some((x) => x.noteId === c.noteId)) {
                citations.push(c);
                setStreamingCitations([...citations]);
              }
            },
            onQuestion: (q) => {
              setIsSearchingNotes(false);
              question = { id: q.questionId, prompt: q.prompt, options: q.options, answer: null };
              setStreamingQuestion(question);
            },
            onPlan: (p) => {
              setIsSearchingNotes(false);
              plan = p;
              setStreamingPlan(p);
            },
            onUsage: (u) => setTotalTokens((prev) => prev + u.inputTokens + u.outputTokens),
            onDone: (messageId) => {
              const assistant: Message = {
                id: messageId,
                role: 'assistant',
                content: text,
                citations: [...citations],
                question,
                plan,
                report: null,
                followUp: false,
                appended: false,
                createdAt: new Date().toISOString(),
              };
              setActiveChat((prev) => (prev ? { ...prev, messages: [...prev.messages, assistant] } : prev));
              setStreamingContent('');
              setStreamingCitations([]);
              setStreamingQuestion(null);
              setStreamingPlan(null);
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
          setStreamingPlan(null);
          setIsSearchingNotes(false);
          return;
        }
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true });
          return;
        }
        if (error instanceof ApiError && (error.code === 'ai_not_configured' || error.code === 'ai_provider_not_configured')) {
          setAiNotConfigured(true);
        } else {
          setStreamError(mapDomainErrorMessage(error, t, t.tutor.streamError));
        }
      } finally {
        abortRef.current = null;
        setIsStreaming(false);
        void refreshChats();
      }
    },
    [model.selected, model.effort, chatMode.mode, navigate, refreshChats, t],
  );

  // Open a chat; a chat created from the new-session view carries its first message in the navigation state.
  useEffect(() => {
    setOpenPlanId(null);
    if (!chatId) {
      setActiveChat(null);
      setLoadState('idle');
      return;
    }
    const initial = (location.state as { initial?: string } | null)?.initial;
    if (initial) {
      // StrictMode runs this effect twice: the first run sends, both skip the reload.
      if (initialSentRef.current === chatId) return;
      initialSentRef.current = chatId;
      const now = new Date().toISOString();
      setActiveChat({ id: chatId, title: '', createdAt: now, updatedAt: now, messages: [] });
      setLoadState('ready');
      navigate(location.pathname, { replace: true, state: null });
      void runTurn(chatId, { content: initial }, initial);
      return;
    }
    void loadChat(chatId);
    // runTurn changes with the selected model: only a chat switch reloads.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chatId]);

  // /tutor?area=<folderId> (from the Exams dashboard): prefill the empty input with the area name.
  useEffect(() => {
    if (!areaId) return;
    let live = true;
    listAreas().then(
      (areas) => {
        const name = areas.find((a) => a.folderId === areaId)?.name;
        if (live && name) setAreaDraft(t.study.tutorPrefill.replace('{name}', name));
      },
      () => undefined,
    );
    return () => {
      live = false;
    };
  }, [areaId, t]);

  const openQuestion = useMemo(
    () => streamingQuestion ?? (activeChat && !isStreaming ? openQuestionOf(activeChat.messages) : null),
    [streamingQuestion, activeChat, isStreaming],
  );
  useEffect(() => {
    if (chatId) setWaiting(chatId, openQuestion !== null);
  }, [chatId, openQuestion, setWaiting]);

  // Follow the stream while the reader is at the bottom.
  useLayoutEffect(() => {
    const el = scrollRef.current;
    if (el && stickRef.current) el.scrollTop = el.scrollHeight;
  }, [activeChat, streamingContent, streamingQuestion, loadState]);

  const sendText = async (content: string) => {
    if (chatId) {
      void runTurn(chatId, { content }, content);
      return;
    }
    try {
      const created = await createChat();
      navigate(`/tutor/${created.id}`, { state: { initial: content } });
      void refreshChats();
    } catch (error) {
      setStreamError(mapDomainErrorMessage(error, t, t.tutor.loadChatsError));
    }
  };

  const submitAnswer = async (answer: QuestionAnswer) => {
    if (!chatId) return;
    setActiveChat((prev) =>
      prev
        ? {
            ...prev,
            messages: prev.messages.map((m) =>
              m.question && m.question.id === answer.questionId ? { ...m, question: { ...m.question, answer } } : m,
            ),
          }
        : prev,
    );
    await runTurn(chatId, { answer });
  };

  const dock = (
    <div className="relative bg-background pb-5">
      <div aria-hidden className="pointer-events-none absolute inset-x-0 bottom-full h-16 bg-gradient-to-t from-background to-transparent" />
      <TutorDock
        busy={isStreaming}
        question={openQuestion}
        onSend={(c) => void sendText(c)}
        onStop={() => abortRef.current?.abort()}
        onSubmitAnswer={submitAnswer}
        totalTokens={totalTokens}
        configuredProviders={model.configured}
        selectedModel={model.selected}
        onModelChange={model.select}
        mode={chatMode.mode}
        onModeChange={chatMode.setMode}
        effort={model.effort}
        onEffortChange={model.setEffort}
        initialDraft={areaDraft}
        followUp={lastIsReport && !isStreaming}
      />
    </div>
  );

  let body;
  if (!chatId) {
    body = (
      <div className="flex size-full flex-col items-center justify-center gap-3 p-8 text-center">
        <h1 className="font-title text-3xl tracking-tight">{t.tutor.newSessionTitle}</h1>
        <p className="max-w-md text-sm text-muted-foreground">{t.tutor.newSessionHint}</p>
      </div>
    );
  } else if (loadState === 'loading') {
    body = (
      <p role="status" className="p-8 text-center text-sm text-muted-foreground">
        {t.tutor.loadingChat}
      </p>
    );
  } else if (loadState === 'not_found') {
    body = <p className="p-8 text-center text-sm text-muted-foreground">{t.tutor.notFoundChat}</p>;
  } else if (loadState === 'error') {
    body = (
      <div role="alert" className="flex flex-col items-center gap-3 p-8">
        <p className="text-sm text-destructive">{loadError}</p>
        <button type="button" onClick={() => void loadChat(chatId)} className="rounded-sm border px-3 py-1.5 text-xs hover:bg-accent">
          {t.common.retry}
        </button>
      </div>
    );
  } else {
    body = (
      <div data-session-surface="" className={cn(COLUMN, 'flex flex-col gap-4 pt-4 pb-6')}>
        {activeChat && activeChat.messages.length === 0 && !isStreaming ? (
          <div className="flex flex-col items-center gap-3 p-8 text-center">
            <h2 className="text-lg font-medium">{t.tutor.newSessionTitle}</h2>
            <p className="text-sm text-muted-foreground">{t.tutor.emptyMessages}</p>
          </div>
        ) : null}

        {activeChat?.messages.map((msg) =>
          msg.role === 'user' ? (
            <div key={msg.id} className="group flex w-full max-w-[95%] flex-col gap-2 ml-auto justify-end">
              <div className="ml-auto w-fit max-w-full overflow-hidden rounded-lg bg-secondary px-4 py-3 text-sm text-foreground">
                <p className="lh-prose whitespace-pre-wrap">{msg.content}</p>
              </div>
            </div>
          ) : (
            <div key={msg.id} className="flex w-full max-w-[95%] flex-col gap-3 text-sm">
              {msg.content ? <TutorMessage content={msg.content} /> : null}
              {msg.question && msg.question.answer ? <AnsweredCard question={msg.question} /> : null}
              {msg.plan ? <PlanChip plan={msg.plan} onOpen={() => { setOpenReport(null); setOpenPlanId(msg.plan?.planId ?? null); }} /> : null}
              {msg.plan?.status === 'running' ? (
                <ResearchProgress plan={msg.plan} run={run} cancelling={cancelling} onCancel={() => void cancelRun(msg.plan as ResearchPlan)} />
              ) : null}
              {msg.plan?.status === 'failed' || msg.plan?.status === 'cancelled' ? (
                <p role="alert" className="text-xs text-destructive">
                  {msg.plan.status === 'cancelled' ? t.tutor.researchCancelled : mapErrorCodeMessage(msg.plan.errorCode, t, t.tutor.researchFailed)}
                </p>
              ) : null}
              {msg.report ? <ReportChip report={msg.report} onOpen={() => { setOpenPlanId(null); setOpenReport(msg.report); }} /> : null}
              <CitationChips citations={msg.citations} label={t.tutor.citationsLabel} />
              {msg.followUp && chatId && chatReport ? (
                <AppendToReportButton
                  chatId={chatId}
                  messageId={msg.id}
                  appended={msg.appended}
                  onAppended={markAppended}
                  onOpenReport={() => { setOpenPlanId(null); setOpenReport(chatReport); }}
                />
              ) : null}
            </div>
          ),
        )}

        {isStreaming ? (
          <div aria-live="polite" className="flex w-full max-w-[95%] flex-col gap-3 text-sm">
            {isSearchingNotes ? (
              <p className="inline-flex items-center gap-2 text-xs text-muted-foreground">
                <BrailleSpinner />
                <span>{t.tutor.searchingNotes}</span>
              </p>
            ) : null}
            {streamingContent ? <TutorMessage streaming content={streamingContent} /> : null}
            {streamingPlan ? <PlanChip plan={streamingPlan} onOpen={() => setOpenPlanId(streamingPlan.planId)} /> : null}
            {!streamingContent && !isSearchingNotes && !streamingPlan ? <BrailleSpinner /> : null}
            <CitationChips citations={streamingCitations} label={t.tutor.citationsLabel} />
          </div>
        ) : null}

        {aiNotConfigured ? (
          <div role="alert" className="rounded-lg border border-warning/50 bg-card p-3.5 text-sm">
            <span>{t.tutor.aiNotConfiguredPrefix} </span>
            <Link to="/settings" className="font-semibold underline underline-offset-2">
              {t.tutor.aiNotConfiguredLink}
            </Link>
          </div>
        ) : null}
        {streamError ? (
          <p role="alert" className="text-sm text-destructive">
            {streamError}
          </p>
        ) : null}
      </div>
    );
  }

  const showDock = !chatId || loadState === 'ready';
  const openPlan =
    openPlanId && chatId
      ? (activeChat?.messages.find((m) => m.plan?.planId === openPlanId)?.plan ??
        (streamingPlan?.planId === openPlanId ? streamingPlan : null))
      : null;
  return (
    <div className="flex h-full min-h-0">
    <section aria-label={t.tutor.heading} className="flex h-full min-h-0 min-w-0 flex-1 flex-col">
      <div
        ref={scrollRef}
        role="log"
        onScroll={(e) => {
          const el = e.currentTarget;
          stickRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 120;
        }}
        className="min-h-0 flex-1 overflow-y-auto"
      >
        {body}
      </div>
      {showDock ? dock : null}
    </section>
    {openPlan && chatId ? (
      <PlanPanel key={openPlan.planId} chatId={chatId} plan={openPlan} onChange={syncPlan} model={model.selected} runState={run} onClose={() => setOpenPlanId(null)} />
    ) : null}
    {openReport ? <ReportPanel key={openReport.fileId} version={reportVersion} report={openReport} onClose={() => setOpenReport(null)} /> : null}
    </div>
  );
}
