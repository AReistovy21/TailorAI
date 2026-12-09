// Derived from LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness) components/composer.tsx; see NOTICE.md.
// Content row of the dock shell: Enter sends, Shift+Enter is a newline; the button is Send, or Stop while a turn runs.
import { CornerDownLeftIcon, SquareIcon } from 'lucide-react';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';

/** What one Enter press does: stop is only the button's job here (no steering: a turn cannot take a second message). */
export function enterAction(state: { busy: boolean; canSend: boolean }): 'send' | 'none' {
  return !state.busy && state.canSend ? 'send' : 'none';
}

interface ComposerProps {
  busy: boolean;
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  onStop: () => void;
  placeholder?: string;
  autoFocus?: boolean;
}

export function Composer({ busy, value, onChange, onSend, onStop, placeholder, autoFocus }: ComposerProps) {
  const t = useT();
  const canSend = value.trim().length > 0;
  const act = () => {
    if (enterAction({ busy, canSend }) === 'send') onSend();
  };
  const showStop = busy;
  return (
    <form
      data-testid="composer"
      className="flex items-end gap-1.5 p-1.5"
      onSubmit={(e) => {
        e.preventDefault();
        if (showStop) onStop();
        else act();
      }}
    >
      <label htmlFor="tutor-message-input" className="sr-only">
        {t.tutor.inputLabel}
      </label>
      <textarea
        id="tutor-message-input"
        name="content"
        rows={1}
        value={value}
        autoFocus={autoFocus}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && (e.metaKey || e.ctrlKey || !e.shiftKey)) {
            e.preventDefault();
            act();
          }
        }}
        placeholder={placeholder ?? t.tutor.inputPlaceholder}
        className="field-sizing-content lh-input max-h-48 min-h-10 flex-1 resize-none bg-transparent px-2.5 py-2 outline-none placeholder:text-muted-foreground"
      />
      <button
        type="submit"
        aria-label={showStop ? t.tutor.stopStreaming : t.tutor.sendButton}
        disabled={!showStop && !canSend}
        className={cn(
          'flex size-10 shrink-0 items-center justify-center rounded-[10px] transition-colors',
          showStop ? 'bg-secondary text-foreground hover:bg-accent' : 'bg-primary text-primary-foreground hover:opacity-90 disabled:opacity-40',
        )}
      >
        {showStop ? <SquareIcon className="size-4" /> : <CornerDownLeftIcon className="size-5" />}
      </button>
    </form>
  );
}
