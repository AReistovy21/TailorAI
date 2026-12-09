// Derived from LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness) components/model-picker-pill.tsx and model-picker.tsx; see NOTICE.md.
// The model pill: provider + model from the providers configured in Settings (N1). The effort pill is EffortPill.tsx.
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { AI_MODEL_SUGGESTIONS, modelLabel, type AiProvider } from '@/features/settings/aiApi';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import type { ModelChoice } from '../api';

const MODEL_ID = /^[A-Za-z0-9_.:/-]{1,100}$/;

interface ModelPillProps {
  configured: AiProvider[];
  selected: ModelChoice | null;
  onSelect: (next: ModelChoice) => void;
}

export function ModelPill({ configured, selected, onSelect }: ModelPillProps) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const [custom, setCustom] = useState('');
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

  if (configured.length === 0 || !selected) return null;

  const pick = (next: ModelChoice) => {
    onSelect(next);
    setOpen(false);
  };
  const submitCustom = (e: FormEvent) => {
    e.preventDefault();
    const model = custom.trim();
    if (!MODEL_ID.test(model)) return;
    pick({ provider: selected.provider, model });
    setCustom('');
  };

  return (
    <div ref={rootRef} className="relative">
      <button
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={t.tutor.modelPickerLabel}
        data-testid="model-pill"
        onClick={() => setOpen((v) => !v)}
        className="flex items-center gap-1.5 rounded-full border bg-card/85 px-2.5 py-1 font-ui text-xs shadow-lg backdrop-blur transition-colors hover:border-border hover:bg-muted"
      >
        <span className="text-card-foreground">{modelLabel(selected.model)}</span>
        <span aria-hidden className="text-xs text-muted-foreground">▾</span>
      </button>
      {open ? (
        <div
          role="menu"
          data-lh-menu-options=""
          className="absolute right-0 bottom-full z-30 mb-1.5 w-64 rounded-xl border bg-card p-1.5 text-xs shadow-xl"
        >
          {configured.map((provider) => {
            const models = AI_MODEL_SUGGESTIONS[provider];
            const withSelected =
              selected.provider === provider && !models.includes(selected.model) ? [selected.model, ...models] : models;
            return (
              <div key={provider} role="group" aria-label={t.settings.ai.providers[provider]}>
                <div className="px-2 pt-1.5 pb-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">
                  {t.settings.ai.providers[provider]}
                </div>
                {withSelected.map((model) => {
                  const active = selected.provider === provider && selected.model === model;
                  return (
                    <button
                      key={model}
                      type="button"
                      role="menuitemradio"
                      aria-checked={active}
                      onClick={() => pick({ provider, model })}
                      className={cn(
                        'flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left font-mono hover:bg-accent',
                        active && 'bg-accent',
                      )}
                    >
                      <span className="truncate">{modelLabel(model)}</span>
                    </button>
                  );
                })}
              </div>
            );
          })}
          <form onSubmit={submitCustom} className="mt-1 border-t border-border/60 p-1.5">
            <label htmlFor="tutor-model-custom" className="sr-only">
              {t.tutor.modelNameLabel}
            </label>
            <input
              id="tutor-model-custom"
              value={custom}
              onChange={(e) => setCustom(e.target.value)}
              placeholder={t.tutor.modelNamePlaceholder}
              autoComplete="off"
              spellCheck={false}
              className="w-full rounded-md border border-border/70 bg-background/60 px-2 py-1 font-mono text-xs outline-none placeholder:font-sans placeholder:text-muted-foreground"
            />
          </form>
        </div>
      ) : null}
    </div>
  );
}
