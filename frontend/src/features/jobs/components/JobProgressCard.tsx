import { AlertCircle, CheckCircle2, Clock, Loader2 } from 'lucide-react';
import { Badge, type BadgeVariant } from '@/components/ui/badge';
import { Progress } from '@/components/ui/progress';
import type { JobStatus } from '@/features/jobs/api';
import type { JobStreamError } from '@/features/jobs/hooks/useJobStream';

export interface JobProgressCardProps {
  jobId: string | null | undefined;
  status: JobStatus | null;
  progress: number;
  message: string | null;
  error: JobStreamError | null;
  isLoading: boolean;
  isComplete: boolean;
  isError: boolean;
  isEmpty: boolean;
}

const STATUS_META: Record<JobStatus, { label: string; variant: BadgeVariant }> = {
  queued: { label: 'In coda', variant: 'neutral' },
  running: { label: 'In esecuzione', variant: 'info' },
  succeeded: { label: 'Completato', variant: 'success' },
  failed: { label: 'Non riuscito', variant: 'danger' },
  cancelled: { label: 'Annullato', variant: 'warning' },
};

function resolveBadge(
  status: JobStatus | null,
  isLoading: boolean,
  isComplete: boolean,
  isError: boolean,
): { label: string; variant: BadgeVariant } {
  if (isError) {
    return status === 'cancelled' ? STATUS_META.cancelled : STATUS_META.failed;
  }
  if (isComplete) {
    return STATUS_META.succeeded;
  }
  if (isLoading) {
    return { label: 'Connessione…', variant: 'info' };
  }
  if (status) {
    return STATUS_META[status];
  }
  return { label: 'In attesa', variant: 'neutral' };
}

export function JobProgressCard({
  jobId,
  status,
  progress,
  message,
  error,
  isLoading,
  isComplete,
  isError,
  isEmpty,
}: JobProgressCardProps) {
  if (isEmpty) {
    return (
      <section
        aria-label="Avanzamento job"
        className="rounded-2xl border border-borderSubtle bg-surface p-6"
      >
        <div className="flex items-center gap-3 text-slate-300">
          <Clock className="h-5 w-5 shrink-0 text-slate-400" aria-hidden="true" />
          <div className="min-w-0">
            <h2 className="text-[15px] font-semibold text-slate-50">Avanzamento job</h2>
            <p className="mt-1 text-sm text-slate-400">
              Nessun job selezionato. Avvia o seleziona un job per seguirne lo stato in tempo reale.
            </p>
          </div>
        </div>
      </section>
    );
  }

  const badge = resolveBadge(status, isLoading, isComplete, isError);
  const clampedProgress = Math.min(100, Math.max(0, Math.round(progress)));
  const indicatorClassName = isError
    ? 'bg-statusDanger'
    : isComplete
      ? 'bg-statusSuccess'
      : 'bg-primary';

  return (
    <section
      aria-label="Avanzamento job"
      aria-live="polite"
      className="rounded-2xl border border-borderSubtle bg-surface p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="text-[15px] font-semibold text-slate-50">Avanzamento job</h2>
          {jobId ? (
            <p className="mt-1 truncate font-mono text-xs text-slate-400" translate="no">
              {jobId}
            </p>
          ) : null}
        </div>
        <Badge variant={badge.variant}>
          {isLoading ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin motion-reduce:animate-none" aria-hidden="true" />
          ) : isComplete ? (
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
          ) : isError ? (
            <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
          ) : null}
          <span>{badge.label}</span>
        </Badge>
      </div>

      {isLoading ? (
        <div
          role="status"
          className="mt-5 rounded-xl border border-borderSubtle bg-elevated px-4 py-3 text-sm text-slate-300"
        >
          Connessione allo stream del job…
        </div>
      ) : null}

      {isError && error ? (
        <div
          role="alert"
          className="mt-5 rounded-xl border border-statusDanger/30 bg-statusDanger/10 px-4 py-3 text-sm text-red-200"
        >
          <p className="font-medium text-slate-50">Errore durante lo streaming</p>
          <p className="mt-1 break-words text-red-200">{error.message}</p>
          {error.code ? (
            <p className="mt-1 font-mono text-xs text-red-300/80" translate="no">
              {error.code}
            </p>
          ) : null}
        </div>
      ) : null}

      {!isLoading && !isError ? (
        <div className="mt-5 space-y-3">
          <div className="flex items-center justify-between gap-2 text-sm">
            <span className="text-slate-400">Completamento</span>
            <span className="font-mono font-semibold tabular-nums text-slate-50">
              {clampedProgress}%
            </span>
          </div>
          <Progress
            value={clampedProgress}
            label="Avanzamento del job"
            indicatorClassName={indicatorClassName}
          />
          {message ? (
            <p className="break-words text-sm text-slate-300">{message}</p>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
