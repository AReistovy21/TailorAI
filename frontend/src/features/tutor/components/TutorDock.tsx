// Derived from LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness) components/chat.tsx (DockOverlay) and stats-bar.tsx; see NOTICE.md.
// The bottom dock: one rounded shell holding the composer or, while a question is open, the question card; beneath it the stats row
// (token count, dictation strip, model pill).
import { useCallback, useEffect, useRef, useState } from 'react';
import { useT } from '@/lib/i18n';
import type { Effort, ModelChoice, QuestionAnswer, TutorQuestion } from '../api';
import type { AiProvider } from '@/features/settings/aiApi';
import { useVoiceDictation } from '../hooks/useVoiceDictation';
import { Composer } from './Composer';
import { DictationBar } from './DictationBar';
import { EffortPill } from './EffortPill';
import { ModelPill } from './ModelPill';
import { ModePill } from './ModePill';
import { NO_WEB_PROVIDERS, type ChatMode } from '../hooks/useChatMode';
import { QuestionCard } from './QuestionCard';

/** "12.3k tokens": we know no context window, so there is no denominator. */
export function formatTokens(tokens: number): string {
  if (tokens >= 1_000_000) return `${(tokens / 1_000_000).toFixed(1)}M`;
  if (tokens >= 1000) return `${(tokens / 1000).toFixed(1)}k`;
  return String(tokens);
}

interface TutorDockProps {
  busy: boolean;
  /** The open question that owns the dock, if any. */
  question: TutorQuestion | null;
  onSend: (content: string) => void;
  onStop: () => void;
  onSubmitAnswer: (answer: QuestionAnswer) => Promise<void> | void;
  totalTokens: number;
  configuredProviders: AiProvider[];
  selectedModel: ModelChoice | null;
  onModelChange: (next: ModelChoice) => void;
  mode: ChatMode;
  onModeChange: (next: ChatMode) => void;
  effort: Effort | null;
  onEffortChange: (next: Effort) => void;
  /** Text put in the empty input once (study dashboard link). */
  initialDraft?: string;
  /** Research mode with a finished report as the last message: follow-up placeholder and suggestion chips. */
  followUp?: boolean;
}

export function TutorDock({
  busy,
  question,
  onSend,
  onStop,
  onSubmitAnswer,
  totalTokens,
  configuredProviders,
  selectedModel,
  onModelChange,
  mode,
  onModeChange,
  effort,
  onEffortChange,
  initialDraft,
  followUp = false,
}: TutorDockProps) {
  const t = useT();
  const placeholders: Record<ChatMode, string> = {
    tutor: t.tutor.placeholderTutor,
    explain: t.tutor.placeholderExplain,
    research: t.tutor.placeholderResearch,
  };
  const suggestions = [t.tutor.followUpVerify, t.tutor.followUpMissing, t.tutor.followUpDeepen];
  const showChips = followUp && mode === 'research' && !question;
  const [draft, setDraft] = useState('');
  useEffect(() => {
    if (initialDraft) setDraft((cur) => cur || initialDraft);
  }, [initialDraft]);
  const draftRef = useRef(draft);
  draftRef.current = draft;

  const appendFinal = useCallback((chunk: string) => {
    const cur = draftRef.current;
    setDraft(cur.trim() ? `${cur.trimEnd()} ${chunk}` : chunk);
  }, []);
  const voice = useVoiceDictation(appendFinal);

  const send = () => {
    const content = draft.trim();
    if (!content || busy) return;
    if (voice.isRecording) voice.stop();
    setDraft('');
    onSend(content);
  };

  const shown = voice.interimText ? (draft.trim() ? `${draft.trimEnd()} ${voice.interimText}` : voice.interimText) : draft;

  return (
    <div className="mx-auto w-full max-w-[46rem] px-4">
      {showChips ? (
        <div role="group" aria-label={t.tutor.followUpChipsLabel} className="mb-2 flex flex-wrap gap-2">
          {suggestions.map((s) => (
            <button
              key={s}
              type="button"
              disabled={busy}
              onClick={() => onSend(s)}
              className="rounded-full border bg-card px-3 py-1 text-xs hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
            >
              {s}
            </button>
          ))}
        </div>
      ) : null}
      <div data-attachment-composer="" className="overflow-hidden rounded-2xl border bg-card shadow-lg">
        <div key={question ? `q-${question.id}` : 'composer'} className="dock-variant flow-root">
          {question ? (
            <QuestionCard question={question} disabled={busy} onSubmitAnswer={onSubmitAnswer} />
          ) : (
            <Composer busy={busy} value={shown} onChange={setDraft} onSend={send} onStop={onStop} placeholder={showChips ? t.tutor.placeholderFollowUp : placeholders[mode]} autoFocus />
          )}
        </div>
      </div>
      <div
        data-testid="stats-bar"
        className="relative flex items-center justify-between gap-3 px-3 pt-2 text-xs text-muted-foreground"
      >
        <span data-testid="token-count" className="flex items-center gap-1.5 tabular-nums">
          {totalTokens > 0 ? `${formatTokens(totalTokens)} ${t.tutor.tokensSuffix}` : ''}
        </span>
        <div className="flex min-w-0 flex-1 items-center justify-center">
          {question ? null : <DictationBar dictation={voice} disabled={busy} />}
        </div>
        <div className="flex items-center gap-1.5">
          <ModePill mode={mode} onSelect={onModeChange} />
          <EffortPill provider={selectedModel?.provider ?? null} value={effort} onSelect={onEffortChange} />
          <ModelPill configured={configuredProviders} selected={selectedModel} onSelect={onModelChange} />
        </div>
      </div>
      {mode !== 'tutor' ? (
        <p data-testid="explain-hint" className="px-3 pt-1 text-xs text-muted-foreground">
          {mode === 'research' ? t.tutor.researchHint : t.tutor.explainHint}
        </p>
      ) : null}
      {mode !== 'tutor' && selectedModel && NO_WEB_PROVIDERS.includes(selectedModel.provider) ? (
        <p role="alert" data-testid="explain-no-web" className="px-3 pt-1 text-xs text-destructive">
          {mode === 'research' ? t.tutor.researchNoWeb : t.tutor.explainNoWeb}
        </p>
      ) : null}
    </div>
  );
}
