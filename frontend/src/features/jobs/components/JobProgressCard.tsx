import { AlertCircle, CheckCircle2, Clock, Loader2 } from 'lucide-react';
import { Badge, type BadgeVariant } from '@/components/ui/badge';
import { TapeProgress, type TapeProgressTone } from '@/components/ui/TapeProgress';
import type { JobStatus } from '@/features/jobs/api';
import type { JobStreamError } from '@/features/jobs/hooks/useJobStream';
import { formatEta, formatSpeed } from '@/lib/format';
import { useLanguage } from '@/lib/i18n';
import type { TranslationDictionary } from '@/lib/i18n/it';

export interface JobProgressCardProps {
  jobId: string | null | undefined;
  status: JobStatus | null;
  progress: number;
  message: string | null;
  bytesPerSecond?: number | null;
  etaSeconds?: number | null;
  error: JobStreamError | null;
  isLoading: boolean;
  isComplete: boolean;
  isError: boolean;
  isEmpty: boolean;
}

function resolveBadge(
  status: JobStatus | null,
  isLoading: boolean,
  isComplete: boolean,
  isError: boolean,
  t: TranslationDictionary,
): { label: string; variant: BadgeVariant } {
  const statusMeta: Record<JobStatus, { label: string; variant: BadgeVariant }> = {
    queued: { label: t.jobs.queuedBadge, variant: 'neutral' },
    running: { label: t.jobs.runningBadge, variant: 'info' },
    succeeded: { label: t.jobs.succeededBadge, variant: 'success' },
    failed: { label: t.jobs.failedBadge, variant: 'danger' },
    cancelled: { label: t.jobs.cancelledBadge, variant: 'warning' },
  };

  if (isError) {
    return status === 'cancelled' ? statusMeta.cancelled : statusMeta.failed;
  }
  if (isComplete) {
    return statusMeta.succeeded;
  }
  if (isLoading) {
    return { label: t.jobs.connectingBadge, variant: 'info' };
  }
  if (status) {
    return statusMeta[status];
  }
  return { label: t.jobs.waitingBadge, variant: 'neutral' };
}

export function JobProgressCard({
  jobId,
  status,
  progress,
  message,
  bytesPerSecond = null,
  etaSeconds = null,
  error,
  isLoading,
  isComplete,
  isError,
  isEmpty,
}: JobProgressCardProps) {
  const { language, t } = useLanguage();

  if (isEmpty) {
    return (
      <section
        aria-label={t.jobs.ariaLabel}
        className="rounded-2xl border border-borderSubtle bg-surface p-6"
      >
        <div className="flex items-center gap-3 text-slate-300">
          <Clock className="h-5 w-5 shrink-0 text-slate-400" aria-hidden="true" />
          <div className="min-w-0">
            <h2 className="text-[15px] font-semibold text-slate-50">{t.jobs.heading}</h2>
            <p className="mt-1 text-sm text-slate-400">{t.jobs.emptyDescription}</p>
          </div>
        </div>
      </section>
    );
  }

  const badge = resolveBadge(status, isLoading, isComplete, isError, t);
  const clampedProgress = Math.min(100, Math.max(0, Math.round(progress)));
  const speedText = formatSpeed(bytesPerSecond, language);
  const etaText = formatEta(etaSeconds, t);
  const tapeTone: TapeProgressTone = isError
    ? 'danger'
    : isComplete
      ? 'success'
      : 'default';

  return (
    <section
      aria-label={t.jobs.ariaLabel}
      aria-live="polite"
      className="rounded-2xl border border-borderSubtle bg-surface p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="text-[15px] font-semibold text-slate-50">{t.jobs.heading}</h2>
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
          {t.jobs.connectingStream}
        </div>
      ) : null}

      {isError && error ? (
        <div
          role="alert"
          className="mt-5 rounded-xl border border-statusDanger/30 bg-statusDanger/10 px-4 py-3 text-sm text-red-200"
        >
          <p className="font-medium text-slate-50">{t.jobs.streamErrorHeading}</p>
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
            <span className="text-slate-400">{t.jobs.completionLabel}</span>
            <span className="font-mono font-semibold tabular-nums text-slate-50">
              {clampedProgress}%
            </span>
          </div>
          <TapeProgress
            value={clampedProgress}
            label={t.jobs.progressLabel}
            tone={tapeTone}
          />
          {speedText || etaText ? (
            <p className="flex flex-wrap items-center gap-x-2 font-mono text-xs tabular-nums text-foreground">
              {speedText ? <span>{speedText}</span> : null}
              {speedText && etaText ? <span aria-hidden="true">·</span> : null}
              {etaText ? <span>{etaText}</span> : null}
            </p>
          ) : null}
          {message ? (
            <p className="break-words text-sm text-slate-300">{message}</p>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
