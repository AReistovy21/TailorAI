// Live view of a running research: steps as a checklist, a Google-style feed under the active step, elapsed time, cancel.
import { useEffect, useRef, useState } from 'react';
import { Check, Circle, Loader2, X } from 'lucide-react';
import { useT } from '@/lib/i18n';
import type { ResearchPlan } from '../api';
import { DONE_ICON_CLASS, latestLine, safeUrl, type FeedLine, type RunState, type StepState } from '../lib/research';

function useElapsed(): string {
  const [s, setS] = useState(0);
  useEffect(() => {
    const id = window.setInterval(() => setS((v) => v + 1), 1000);
    return () => window.clearInterval(id);
  }, []);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

// Screen readers hear the newest line at most every 4 seconds, not every line.
function useThrottled<T>(value: T, ms: number): T {
  const [v, setV] = useState(value);
  const latest = useRef(value);
  latest.current = value;
  useEffect(() => {
    const id = window.setInterval(() => setV(latest.current), ms);
    return () => window.clearInterval(id);
  }, [ms]);
  return v;
}

const lineLabel = (kind: FeedLine['kind'], t: ReturnType<typeof useT>) =>
  kind === 'search' ? t.tutor.researchSearching : kind === 'note' ? t.tutor.researchConsulting : t.tutor.researchReading;

function Line({ line }: { line: FeedLine }) {
  const t = useT();
  const href = safeUrl(line.url);
  return (
    <li className="research-line truncate">
      <span className="text-muted-foreground">{lineLabel(line.kind, t)} </span>
      {href ? (
        <a href={href} target="_blank" rel="noopener noreferrer" className="underline underline-offset-2">
          {line.text}
        </a>
      ) : (
        <span>{line.text}</span>
      )}
    </li>
  );
}

interface Props {
  plan: ResearchPlan;
  run: RunState;
  onCancel: () => void;
  cancelling: boolean;
  compact?: boolean;
}

export function ResearchProgress({ plan, run, onCancel, cancelling, compact = false }: Props) {
  const t = useT();
  const elapsed = useElapsed();
  const [confirming, setConfirming] = useState(false);
  const state = (i: number): StepState => run.steps[i] ?? 'pending';
  const activeIndex = plan.steps.findIndex((_, i) => state(i) === 'running');
  const lastLine = run.lines[run.lines.length - 1];
  const announce = useThrottled(lastLine ? `${lineLabel(lastLine.kind, t)} ${lastLine.text}` : '', 4000);

  return (
    <div data-testid="research-progress" className="rounded-lg border bg-card p-3 text-sm">
      <div className="mb-2 flex items-center justify-between gap-2">
        <span className="font-medium">{t.tutor.researchRunning}</span>
        <span className="tabular-nums text-xs text-muted-foreground" aria-label={t.tutor.researchElapsed}>{elapsed}</span>
      </div>
      <p className="sr-only" aria-live="polite">{announce}</p>
      <ol className="space-y-2">
        {plan.steps.map((s, i) => {
          const st = state(i);
          const line = latestLine(run, i);
          const showFeed = i === activeIndex && line !== undefined && !compact;
          return (
            <li key={s.id} data-testid={`research-step-${i}`} data-state={st}>
              <div className="flex items-start gap-2">
                <span className="mt-0.5 shrink-0" role="img" aria-label={t.tutor.researchStepState[st]}>
                  {st === 'running' ? <Loader2 className="size-4 animate-spin motion-reduce:animate-none" aria-hidden="true" /> : null}
                  {st === 'done' ? <Check className={DONE_ICON_CLASS} aria-hidden="true" /> : null}
                  {st === 'failed' ? <X className="size-4 text-destructive" aria-hidden="true" /> : null}
                  {st === 'pending' ? <Circle className="size-4 text-muted-foreground" aria-hidden="true" /> : null}
                </span>
                <span className={st === 'pending' ? 'text-muted-foreground' : undefined}>{s.question}</span>
              </div>
              {showFeed && line ? (
                <ul data-testid="research-feed" className="ml-6 mt-1 text-xs">
                  <Line key={`${line.kind}-${line.text}`} line={line} />
                </ul>
              ) : null}
            </li>
          );
        })}
      </ol>
      <div className="mt-3">
        {confirming ? (
          <span role="alertdialog" aria-label={t.tutor.researchCancelConfirm} className="flex flex-wrap items-center gap-2 text-xs">
            <span>{t.tutor.researchCancelConfirm}</span>
            <button type="button" autoFocus disabled={cancelling} onClick={onCancel} className="rounded-md border bg-accent px-3 py-1.5 hover:bg-accent/80 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50">
              {t.tutor.researchCancelYes}
            </button>
            <button type="button" onClick={() => setConfirming(false)} className="rounded-md border px-3 py-1.5 hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
              {t.tutor.researchCancelNo}
            </button>
          </span>
        ) : (
          <button type="button" onClick={() => setConfirming(true)} className="rounded-md border px-3 py-1.5 text-xs hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
            {t.tutor.researchCancel}
          </button>
        )}
      </div>
    </div>
  );
}
