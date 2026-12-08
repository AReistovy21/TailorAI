import { AlertCircle, X } from 'lucide-react';

export interface ColabErrorToastProps {
  message: string | null;
  code?: string | null;
  onDismiss: () => void;
  dismissAriaLabel: string;
}

export function ColabErrorToast({
  message,
  code = null,
  onDismiss,
  dismissAriaLabel,
}: ColabErrorToastProps) {
  if (!message) {
    return null;
  }

  return (
    <div
      role="alert"
      aria-live="polite"
      className="flex items-center justify-between gap-3 rounded-field border border-bannerErrorBorder bg-bannerErrorBg px-4 py-3 text-sm text-bannerErrorTitle"
    >
      <div className="flex min-w-0 items-center gap-2.5">
        <AlertCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
        <div className="min-w-0">
          <p className="break-words font-medium text-ink">{message}</p>
          {code ? (
            <code translate="no" className="font-mono text-[11px] text-bannerErrorTitle">
              {code}
            </code>
          ) : null}
        </div>
      </div>
      <button
        type="button"
        onClick={onDismiss}
        aria-label={dismissAriaLabel}
        className="shrink-0 rounded-control p-1 text-current/80 transition-colors hover:bg-white/10 hover:text-current focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
      >
        <X className="h-4 w-4" aria-hidden="true" />
      </button>
    </div>
  );
}
