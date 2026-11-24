import { X } from 'lucide-react';
import { useEffect, useId } from 'react';
import { useT } from '@/lib/i18n';

export interface ConfirmActionDialogProps {
  open: boolean;
  title: string;
  description: string;
  subject?: string;
  confirmLabel: string;
  pendingLabel?: string;
  isPending?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export function ConfirmActionDialog({
  open,
  title,
  description,
  subject,
  confirmLabel,
  pendingLabel,
  isPending = false,
  onConfirm,
  onCancel,
}: ConfirmActionDialogProps) {
  const t = useT();
  const titleId = useId();
  const descId = useId();

  useEffect(() => {
    if (!open) {
      return undefined;
    }
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !isPending) {
        onCancel();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [open, isPending, onCancel]);

  if (!open) {
    return null;
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget && !isPending) {
          onCancel();
        }
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descId}
        className="w-full max-w-md overscroll-contain rounded-panel border border-border bg-surface p-6 text-ink shadow-2xl"
      >
        <div className="flex items-start justify-between gap-4">
          <h3 id={titleId} className="text-base font-semibold text-ink">
            {title}
          </h3>
          <button
            type="button"
            disabled={isPending}
            aria-label={t.providers.dialogs.closeAria}
            onClick={onCancel}
            className="rounded-control border border-borderRaised bg-raised p-1.5 text-muted transition-colors hover:border-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <p id={descId} className="mt-2 text-sm leading-relaxed text-muted">
          {description}
        </p>

        {subject ? (
          <p
            translate="no"
            className="mt-3 rounded-field border border-border bg-page px-3 py-2 font-mono text-xs text-ink"
          >
            {subject}
          </p>
        ) : null}

        <div className="mt-5 flex items-center justify-end gap-2.5">
          <button
            type="button"
            disabled={isPending}
            onClick={onCancel}
            className="inline-flex h-9 items-center justify-center rounded-control border border-borderRaised bg-raised px-4 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            {t.common.cancel}
          </button>
          <button
            type="button"
            disabled={isPending}
            onClick={onConfirm}
            className="inline-flex h-9 items-center justify-center rounded-control border border-bannerErrorBorder bg-bannerErrorBg px-4 text-xs font-semibold text-bannerErrorTitle transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            {isPending && pendingLabel ? pendingLabel : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
