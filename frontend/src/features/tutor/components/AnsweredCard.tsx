// Derived from LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness) components/answered-card.tsx; see NOTICE.md.
// The record of an answered question in the transcript. Ungraded: our backend does not send the right answer.
import { MessageResponse } from '@/components/markdown/MessageResponse';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import type { TutorQuestion } from '../api';
import { ConfidenceRail } from '../confidence-rail';

export function AnsweredCard({ question }: { question: TutorQuestion }) {
  const t = useT();
  const answer = question.answer;
  if (!answer) return null;
  const dontKnow = answer.choice === null;
  return (
    <div data-testid="answered-card" className="rounded-2xl border bg-card p-4">
      <div className="mb-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">{t.tutor.questionLabel}</div>
      <div className="mb-3 font-medium">
        <MessageResponse>{question.prompt}</MessageResponse>
      </div>
      <div className="flex flex-col gap-1.5 text-sm">
        {question.options.map((opt, i) => {
          const sel = answer.choice === i;
          return (
            <div
              key={`${question.id}-${i}`}
              data-selected={sel}
              className={cn('flex items-center gap-2 rounded-lg border px-3 py-1.5', sel && 'border-primary bg-accent')}
            >
              <span className={cn('min-w-0', !sel && 'text-muted-foreground')}>
                <MessageResponse>{opt}</MessageResponse>
              </span>
            </div>
          );
        })}
      </div>
      {dontKnow ? (
        <div className="mt-2 text-sm text-muted-foreground">{t.tutor.answeredDontKnow}</div>
      ) : (
        <div className="mt-3 flex items-center gap-3" data-testid="answered-confidence">
          <ConfidenceRail value={answer.confidence} className="min-w-0 flex-1" />
          <span className="w-[4ch] shrink-0 text-center font-mono text-sm tabular-nums text-muted-foreground">
            {answer.confidence}%
          </span>
        </div>
      )}
      {answer.thinking ? (
        <div data-testid="your-thinking" className="mt-3">
          <div className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{t.tutor.thinkingLabel}</div>
          <p className="mt-1 whitespace-pre-wrap text-sm">{answer.thinking}</p>
        </div>
      ) : null}
    </div>
  );
}
