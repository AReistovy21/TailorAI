// Derived from LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness) components/question-dock.tsx; see NOTICE.md.
// The pending question card of the dock: radio options, a dashed "I don't know", the confidence rail and "Your thinking".
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react';
import { Button } from '@/components/ui/button';
import { MessageResponse } from '@/components/markdown/MessageResponse';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import type { QuestionAnswer, TutorQuestion } from '../api';
import {
  CONFIDENCE_COLORS,
  CONFIDENCE_STOPS,
  DEFAULT_CONFIDENCE_INDEX,
  confidenceRailStyle,
} from '../confidence-rail';

const QC_OPTION_ROW = 'flex items-center gap-3 rounded-lg border px-3 py-2 text-left text-sm outline-none transition-colors';
const QC_OPTION_MARK = 'flex size-4 shrink-0 items-center justify-center rounded-full border';
const QC_CONFIDENCE_LABEL = 'shrink-0 text-xs font-medium uppercase tracking-wide';

/** A keyboard-focused button (or one inside an open menu or dialog) keeps its native Enter; a pointer-clicked one does not. */
function keepsNativeEnter(el: HTMLElement): boolean {
  try {
    if (el.matches(':focus-visible')) return true;
  } catch {
    // pseudo-class unsupported: treat as pointer focus
  }
  return !!el.closest('[role="menu"], [role="dialog"]');
}

type Selection = number | 'dont_know' | null;

interface QuestionCardProps {
  question: TutorQuestion;
  disabled?: boolean;
  onSubmitAnswer: (answer: QuestionAnswer) => Promise<void> | void;
}

function OptionMark({ selected }: { selected: boolean }) {
  return (
    <span className={cn(QC_OPTION_MARK, selected ? 'border-primary bg-primary text-primary-foreground' : 'border-muted-foreground/40')}>
      {selected ? <span className="size-1.5 rounded-full bg-current" /> : null}
    </span>
  );
}

export function QuestionCard({ question, disabled = false, onSubmitAnswer }: QuestionCardProps) {
  const t = useT();
  const [selection, setSelection] = useState<Selection>(null);
  const [confIdx, setConfIdx] = useState(DEFAULT_CONFIDENCE_INDEX);
  const [thinking, setThinking] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const dontKnow = selection === 'dont_know';
  const canSubmit = !disabled && !isSubmitting && selection !== null;
  const confidence = CONFIDENCE_STOPS[confIdx]!;

  const submit = async () => {
    if (!canSubmit) return;
    setIsSubmitting(true);
    try {
      await onSubmitAnswer({
        questionId: question.id,
        choice: selection === 'dont_know' ? null : selection,
        confidence,
        thinking: thinking.trim(),
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  // Enter submits from anywhere outside a typing surface or a keyboard-focused button.
  const submitRef = useRef(submit);
  submitRef.current = submit;
  useEffect(() => {
    const onKey = (e: globalThis.KeyboardEvent) => {
      if (e.key !== 'Enter' || e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey || e.shiftKey) return;
      const target = e.target as HTMLElement | null;
      if (target?.closest('input, textarea, select, [contenteditable="true"]')) return;
      if (target?.tagName === 'BUTTON' && keepsNativeEnter(target)) return;
      e.preventDefault();
      void submitRef.current();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const handleThinkingKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && (!event.shiftKey || event.metaKey || event.ctrlKey)) {
      event.preventDefault();
      void submit();
    }
  };

  return (
    <div data-testid="question-dock" className="relative">
      <div className="max-h-[55dvh] overflow-y-auto px-4 pt-3">
        <div className="mb-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">{t.tutor.questionLabel}</div>
        <div className="mb-3 font-medium">
          <MessageResponse>{question.prompt}</MessageResponse>
        </div>
        <div role="radiogroup" className="flex flex-col gap-2 pb-2">
          {question.options.map((opt, i) => {
            const isSel = selection === i;
            return (
              <button
                key={`${question.id}-${i}`}
                type="button"
                role="radio"
                aria-checked={isSel}
                disabled={disabled || isSubmitting}
                onClick={() => setSelection(i)}
                className={cn(QC_OPTION_ROW, isSel ? 'border-primary bg-accent' : 'hover:bg-accent/50')}
              >
                <OptionMark selected={isSel} />
                <span className="min-w-0">
                  <MessageResponse>{opt}</MessageResponse>
                </span>
              </button>
            );
          })}
          <button
            type="button"
            role="radio"
            aria-checked={dontKnow}
            disabled={disabled || isSubmitting}
            onClick={() => setSelection(dontKnow ? null : 'dont_know')}
            className={cn(QC_OPTION_ROW, 'border-dashed', dontKnow ? 'border-primary text-foreground' : 'text-muted-foreground')}
          >
            <OptionMark selected={dontKnow} />
            <span>{t.tutor.dontKnowOption}</span>
          </button>
        </div>

        <div data-question-confidence="" className="pt-1.5 pb-3.5">
          <div className="flex items-center gap-3">
            <span className={cn(QC_CONFIDENCE_LABEL, dontKnow ? 'text-muted-foreground/50' : 'text-muted-foreground')}>
              {t.tutor.confidenceLabel}
            </span>
            <div className={cn('relative h-4 min-w-0 flex-1', dontKnow && 'opacity-40')} data-testid="confidence-track">
              <div
                aria-hidden
                data-testid="confidence-rail"
                className="pointer-events-none absolute top-1/2 left-2 right-2 h-1.5 -translate-y-1/2 rounded-full border border-border"
                style={confidenceRailStyle(confidence)}
              />
              <input
                type="range"
                min={0}
                max={100}
                step={1}
                value={confidence}
                disabled={dontKnow || disabled || isSubmitting}
                aria-label={t.tutor.confidenceAria}
                aria-valuetext={`${confidence} %`}
                title={t.tutor.confidenceAria}
                data-testid="confidence-slider"
                onChange={(e) => {
                  // Snap to the nearest stop.
                  const v = Number(e.target.value);
                  let best = 0;
                  for (let i = 1; i < CONFIDENCE_STOPS.length; i++) {
                    if (Math.abs(CONFIDENCE_STOPS[i]! - v) < Math.abs(CONFIDENCE_STOPS[best]! - v)) best = i;
                  }
                  setConfIdx(best);
                }}
                style={{ color: CONFIDENCE_COLORS[confIdx] }}
                className={cn(
                  'absolute inset-0 h-4 w-full cursor-pointer appearance-none bg-transparent outline-none',
                  '[&::-webkit-slider-runnable-track]:h-4 [&::-webkit-slider-runnable-track]:bg-transparent',
                  '[&::-webkit-slider-thumb]:size-4 [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:bg-current',
                  '[&::-moz-range-track]:h-4 [&::-moz-range-track]:bg-transparent',
                  '[&::-moz-range-thumb]:size-4 [&::-moz-range-thumb]:appearance-none [&::-moz-range-thumb]:rounded-full [&::-moz-range-thumb]:border-0 [&::-moz-range-thumb]:bg-current',
                )}
              />
            </div>
            <span
              data-testid="confidence-value"
              className={cn('w-[4ch] shrink-0 text-center font-mono text-sm tabular-nums', dontKnow && 'text-muted-foreground/50')}
            >
              {dontKnow ? '—' : `${confidence}%`}
            </span>
          </div>
        </div>
      </div>

      <form
        className="border-t border-border/60 p-1.5"
        onSubmit={(e: FormEvent<HTMLFormElement>) => {
          e.preventDefault();
          void submit();
        }}
      >
        <div data-testid="thinking-field" className="rounded-[10px] border border-border/70 bg-background/60 transition-colors focus-within:border-primary/50">
          <label htmlFor={`thinking-${question.id}`} className="block px-2.5 pt-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">
            {t.tutor.thinkingLabel}
          </label>
          <textarea
            id={`thinking-${question.id}`}
            value={thinking}
            disabled={disabled || isSubmitting}
            onChange={(e) => setThinking(e.target.value)}
            onKeyDown={handleThinkingKeyDown}
            placeholder={t.tutor.thinkingPlaceholder}
            className="field-sizing-content lh-input max-h-48 min-h-[4.5rem] w-full resize-none bg-transparent px-2.5 py-2 outline-none placeholder:text-muted-foreground/70"
          />
          <div className="flex items-center justify-between gap-2 p-1">
            <span aria-hidden className="pl-1.5 text-xs text-muted-foreground">
              {t.tutor.enterSubmitsHint}
            </span>
            <Button type="submit" disabled={!canSubmit} className="ml-auto h-9 rounded-[6px] px-3.5 text-sm font-medium">
              {isSubmitting ? t.tutor.submittingAnswer : t.tutor.submitAnswer}
            </Button>
          </div>
        </div>
      </form>
    </div>
  );
}
