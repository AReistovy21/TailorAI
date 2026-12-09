// The effort pill: low / medium / high for the next message. Only the CLI providers use it; the API providers ignore it, so it is hidden for them.
import { useEffect, useRef, useState } from 'react';
import { EFFORT_PROVIDERS, type AiProvider } from '@/features/settings/aiApi';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { EFFORTS, type Effort } from '../api';

const DEFAULT_EFFORT: Effort = 'medium';

interface EffortPillProps {
  provider: AiProvider | null;
  value: Effort | null;
  onSelect: (next: Effort) => void;
}

export function EffortPill({ provider, value, onSelect }: EffortPillProps) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  if (!provider || !EFFORT_PROVIDERS.includes(provider)) return null;

  const names: Record<Effort, string> = { low: t.tutor.effortLow, medium: t.tutor.effortMedium, high: t.tutor.effortHigh };
  const current = value ?? DEFAULT_EFFORT;

  return (
    <div ref={rootRef} className="relative">
      <button
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={t.tutor.effortLabel}
        data-testid="effort-pill"
        onClick={() => setOpen((v) => !v)}
        className="flex items-center gap-1.5 rounded-full border bg-card/85 px-2.5 py-1 font-ui text-xs shadow-lg backdrop-blur transition-colors hover:border-border hover:bg-muted"
      >
        <span className="text-card-foreground">{names[current]}</span>
        <span aria-hidden className="text-xs text-muted-foreground">▾</span>
      </button>
      {open ? (
        <div role="menu" className="absolute right-0 bottom-full z-30 mb-1.5 w-32 rounded-xl border bg-card p-1.5 text-xs shadow-xl">
          {EFFORTS.map((effort) => (
            <button
              key={effort}
              type="button"
              role="menuitemradio"
              aria-checked={effort === current}
              onClick={() => {
                onSelect(effort);
                setOpen(false);
              }}
              className={cn('flex w-full items-center rounded-md px-2 py-1.5 text-left hover:bg-accent', effort === current && 'bg-accent')}
            >
              {names[effort]}
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}
