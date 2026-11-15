import { AlertTriangle, RefreshCw, X } from 'lucide-react';

export interface SessionErrorBannerProps {
  message: string;
  onReload: () => void;
  onDismiss: () => void;
}

export function SessionErrorBanner({
  message,
  onReload,
  onDismiss,
}: SessionErrorBannerProps) {
  return (
    <div
      role="alert"
      aria-live="polite"
      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-statusDanger/40 bg-surface px-4 py-3 text-sm text-[#F8FAFC]"
    >
      <div className="flex min-w-0 items-center gap-3">
        <AlertTriangle
          className="h-5 w-5 shrink-0 text-statusDanger"
          aria-hidden="true"
        />
        <p className="break-words font-medium">{message}</p>
      </div>
      <div className="flex shrink-0 items-center gap-2">
        <button
          type="button"
          onClick={onReload}
          className="inline-flex items-center gap-2 rounded-lg bg-suitePrimary px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-suiteBright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Ricarica la pagina</span>
        </button>
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Chiudi avviso"
          className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-borderSubtle bg-elevated text-[#94A3B8] transition-colors hover:border-borderHover hover:text-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}
