// The mode selector: Tutor / Explain / Deep Research. Modes not yet supported are shown disabled with a "Soon" badge.
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { AVAILABLE_MODES, CHAT_MODES, type ChatMode } from '../hooks/useChatMode';

interface ModePillProps {
  mode: ChatMode;
  onSelect: (next: ChatMode) => void;
}

export function ModePill({ mode, onSelect }: ModePillProps) {
  const t = useT();
  const names: Record<ChatMode, string> = { tutor: t.tutor.modeTutor, explain: t.tutor.modeExplain, research: t.tutor.modeResearch };
  return (
    <div role="radiogroup" aria-label={t.tutor.modeLabel} data-testid="mode-pill" className="flex items-center gap-0.5 rounded-full border bg-card/85 p-0.5 text-xs">
      {CHAT_MODES.map((m) => {
        const available = AVAILABLE_MODES.includes(m);
        return (
          <button
            key={m}
            type="button"
            role="radio"
            aria-checked={m === mode}
            disabled={!available}
            title={available ? ({ tutor: t.tutor.modeTutorHint, explain: t.tutor.modeExplainHint, research: t.tutor.modeResearchHint })[m] : t.tutor.modeUnavailable}
            onClick={() => onSelect(m)}
            className={cn(
              'flex items-center gap-1 rounded-full px-2 py-0.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
              m === mode ? 'bg-accent text-card-foreground' : 'text-muted-foreground',
              !available && 'cursor-not-allowed opacity-60',
            )}
          >
            {names[m]}
            {available ? null : <span className="rounded bg-muted px-1 text-[10px]">{t.tutor.modeSoon}</span>}
          </button>
        );
      })}
    </div>
  );
}
