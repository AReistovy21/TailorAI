import { useId, useState, type FormEvent, type KeyboardEvent } from 'react';
import { Check } from 'lucide-react';
import { MarkdownView } from '@/components/ui/MarkdownView';
import { useT } from '@/lib/i18n';
import type { QuestionAnswer, TutorQuestion } from '../api';

interface QuestionCardProps {
  question: TutorQuestion;
  disabled?: boolean;
  onSubmitAnswer: (answer: QuestionAnswer) => Promise<void>;
}

type Selection = number | 'dont_know' | null;

export function QuestionCard({ question, disabled = false, onSubmitAnswer }: QuestionCardProps) {
  const t = useT();
  const baseId = useId();
  const isAnswered = question.answer !== null;

  const [selection, setSelection] = useState<Selection>(null);
  const [confidence, setConfidence] = useState(50);
  const [thinking, setThinking] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const selectedValue: Selection = isAnswered
    ? question.answer?.choice === null
      ? 'dont_know'
      : (question.answer?.choice ?? null)
    : selection;
  const displayConfidence = isAnswered ? (question.answer?.confidence ?? 0) : confidence;
  const displayThinking = isAnswered ? (question.answer?.thinking ?? '') : thinking;

  const canSubmit = !isAnswered && !disabled && !isSubmitting && selection !== null;

  const submitCurrent = async () => {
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

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void submitCurrent();
  };

  const handleThinkingKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      void submitCurrent();
    }
  };

  const thinkingId = `${baseId}-thinking`;
  const confidenceId = `${baseId}-confidence`;

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-xl border border-borderRaised bg-surface/90 p-5 space-y-4"
      noValidate
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-semibold tracking-wider text-muted-foreground">
          {t.tutor.questionLabel}
        </span>
        {isAnswered ? (
          <span className="inline-flex items-center gap-1 rounded-full border border-ok/40 bg-ok/10 px-2 py-0.5 text-[11px] font-medium text-ok">
            <Check className="h-3 w-3" aria-hidden="true" />
            <span>{t.tutor.answeredBadge}</span>
          </span>
        ) : null}
      </div>

      <MarkdownView content={question.prompt} className="text-ink" />

      <fieldset disabled={isAnswered || disabled || isSubmitting} className="space-y-2">
        <legend className="sr-only">{t.tutor.questionLabel}</legend>
        {question.options.map((opt, idx) => {
          const isSelected = selectedValue === idx;
          const radioId = `${baseId}-opt-${idx}`;
          return (
            <label
              key={radioId}
              htmlFor={radioId}
              className={`flex cursor-pointer items-start gap-3 rounded-lg border px-3.5 py-2.5 text-[13.5px] transition-colors ${
                isSelected
                  ? 'border-ring bg-accent text-ink'
                  : 'border-border bg-elevated/50 text-ink hover:border-borderRaised'
              } ${isAnswered ? 'cursor-default' : ''}`}
            >
              <input
                id={radioId}
                type="radio"
                name={`question-${question.id}`}
                value={String(idx)}
                checked={isSelected}
                onChange={() => setSelection(idx)}
                className="mt-1 h-4 w-4 shrink-0 accent-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              />
              <span className="min-w-0 flex-1">
                <MarkdownView content={opt} />
              </span>
            </label>
          );
        })}

        <label
          htmlFor={`${baseId}-dont-know`}
          className={`flex cursor-pointer items-center gap-3 rounded-lg border border-dashed px-3.5 py-2.5 text-[13.5px] transition-colors ${
            selectedValue === 'dont_know'
              ? 'border-ring bg-accent text-ink'
              : 'border-borderRaised bg-transparent text-muted-foreground hover:border-muted-foreground hover:text-ink'
          } ${isAnswered ? 'cursor-default' : ''}`}
        >
          <input
            id={`${baseId}-dont-know`}
            type="radio"
            name={`question-${question.id}`}
            value="dont_know"
            checked={selectedValue === 'dont_know'}
            onChange={() => setSelection('dont_know')}
            className="h-4 w-4 shrink-0 accent-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          />
          <span>{t.tutor.dontKnowOption}</span>
        </label>
      </fieldset>

      <div className="space-y-1.5 pt-1">
        <div className="flex items-center justify-between gap-2">
          <label
            htmlFor={confidenceId}
            className="text-[11px] font-semibold tracking-wider text-muted-foreground"
          >
            {t.tutor.confidenceLabel}
          </label>
          <span className="font-mono text-xs font-medium text-ink tabular-nums">
            {displayConfidence}%
          </span>
        </div>
        <input
          id={confidenceId}
          type="range"
          min={0}
          max={100}
          value={displayConfidence}
          disabled={isAnswered || disabled || isSubmitting}
          onChange={(e) => setConfidence(Number(e.target.value))}
          className="h-1.5 w-full cursor-pointer appearance-none rounded-full bg-borderRaised accent-warn disabled:cursor-default"
        />
      </div>

      {!isAnswered || displayThinking ? (
        <div className="space-y-1.5">
          <label
            htmlFor={thinkingId}
            className="block text-[11px] font-semibold tracking-wider text-muted-foreground"
          >
            {t.tutor.thinkingLabel}
          </label>
          {isAnswered ? (
            <p className="rounded-lg border border-border bg-elevated/40 px-3 py-2 text-[13px] text-ink whitespace-pre-wrap">
              {displayThinking}
            </p>
          ) : (
            <textarea
              id={thinkingId}
              rows={2}
              value={thinking}
              disabled={disabled || isSubmitting}
              onChange={(e) => setThinking(e.target.value)}
              onKeyDown={handleThinkingKeyDown}
              placeholder={t.tutor.thinkingPlaceholder}
              className="w-full resize-y rounded-lg border border-border bg-elevated/50 px-3 py-2 text-[13px] text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            />
          )}
        </div>
      ) : null}

      {!isAnswered ? (
        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <span className="text-[11.5px] text-faint">{t.tutor.enterSubmitsHint}</span>
          <button
            type="submit"
            disabled={!canSubmit}
            className="rounded-control bg-primary px-4 py-2 text-[13px] font-semibold text-primary-foreground transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-40"
          >
            {isSubmitting ? t.tutor.submittingAnswer : t.tutor.submitAnswer}
          </button>
        </div>
      ) : null}
    </form>
  );
}
