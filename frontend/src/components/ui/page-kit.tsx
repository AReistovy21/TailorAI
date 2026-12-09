// Page chrome in the look of LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
// Delete dialog frame from components/delete-source-dialog.tsx; eyebrow from question-dock.tsx (QC_LABEL); cards from answered-card.tsx.
import { useEffect, type ReactNode } from 'react';
import { cn } from '@/lib/utils';

/** The small uppercase label above a block (reference QC_LABEL). */
export const EYEBROW = 'text-xs font-medium uppercase tracking-wide text-muted-foreground';
/** The card shell of the reference (answered card, node cards). */
export const CARD = 'rounded-xl border bg-card p-4';

export function PageHeader({
  title,
  subtitle,
  actions,
  id,
}: {
  title: ReactNode;
  subtitle?: string;
  actions?: ReactNode;
  id?: string;
}) {
  return (
    <header className="flex flex-wrap items-start justify-between gap-4">
      <div className="min-w-0">
        <h1 id={id} className="font-title text-2xl">
          {title}
        </h1>
        {subtitle ? <p className="mt-1 text-xs text-muted-foreground">{subtitle}</p> : null}
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </header>
  );
}

export function EmptyState({ title, description }: { title: string; description: string }) {
  return (
    <div className="py-10 text-center">
      <p className="text-sm text-foreground">{title}</p>
      <p className="mt-1 text-xs text-muted-foreground">{description}</p>
    </div>
  );
}

/** An error line with a quiet retry, the reference's failure register. */
export function ErrorLine({ message, retryLabel, onRetry }: { message: string; retryLabel: string; onRetry: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-start gap-2 text-xs text-error">
      <p>{message}</p>
      <button type="button" onClick={onRetry} className="text-foreground underline-offset-2 hover:underline">
        {retryLabel}
      </button>
    </div>
  );
}

export function Notice({ children, role = 'alert' }: { children: ReactNode; role?: 'alert' | 'status' }) {
  return (
    <p role={role} className={cn('text-xs', role === 'alert' ? 'text-error' : 'text-muted-foreground')}>
      {children}
    </p>
  );
}

/** Destructive confirmation in the reference dialog frame: red title, Cancel + Delete pair. */
export function ConfirmDeleteDialog({
  title,
  body,
  confirmLabel,
  cancelLabel,
  busy,
  failure,
  onConfirm,
  onClose,
}: {
  title: string;
  body: string;
  confirmLabel: string;
  cancelLabel: string;
  busy: boolean;
  failure: string | null;
  onConfirm: () => void;
  onClose: () => void;
}) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !busy) onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [busy, onClose]);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-background/80"
      onClick={() => {
        if (!busy) onClose();
      }}
    >
      <div
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="confirm-delete-title"
        onClick={(e) => e.stopPropagation()}
        className="w-[32rem] max-w-[calc(100vw-2rem)] rounded-xl border bg-card p-5 shadow-xl"
      >
        <h2 id="confirm-delete-title" className="text-sm font-semibold text-destructive">
          {title}
        </h2>
        <p className="mt-2 text-xs text-muted-foreground">{body}</p>
        {failure ? (
          <p role="alert" className="mt-3 text-xs text-foreground">
            {failure}
          </p>
        ) : null}
        <div className="mt-4 flex justify-end gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={onClose}
            className="rounded-sm px-3 py-1.5 text-xs text-muted-foreground transition-colors hover:text-foreground disabled:opacity-40"
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={onConfirm}
            className="rounded-sm border border-destructive/50 bg-destructive/10 px-3 py-1.5 text-xs text-destructive transition-colors hover:bg-destructive/20 disabled:opacity-40"
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
