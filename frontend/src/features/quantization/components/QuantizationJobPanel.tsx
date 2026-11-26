import { AlertCircle, CheckCircle2, Clock, Loader2, Terminal } from 'lucide-react';
import { Badge, type BadgeVariant } from '@/components/ui/badge';
import { Progress } from '@/components/ui/progress';
import type { JobStatus } from '@/features/jobs/api';
import type { UseJobStreamResult } from '@/features/jobs/hooks/useJobStream';
import { useT } from '@/lib/i18n';
import type { TranslationDictionary } from '@/lib/i18n/it';

export interface QuantizationJobPanelProps {
  jobId: string | null;
  stream: UseJobStreamResult;
}

function resolveStatusBadge(
  status: JobStatus | null,
  isLoading: boolean,
  isComplete: boolean,
  isError: boolean,
  t: TranslationDictionary,
): { label: string; variant: BadgeVariant } {
  const statusMap: Record<JobStatus, { label: string; variant: BadgeVariant }> = {
    queued: { label: t.jobs.queuedBadge, variant: 'neutral' },
    running: { label: t.jobs.runningBadge, variant: 'info' },
    succeeded: { label: t.jobs.succeededBadge, variant: 'success' },
    failed: { label: t.jobs.failedBadge, variant: 'danger' },
    cancelled: { label: t.jobs.cancelledBadge, variant: 'warning' },
  };

  if (isError) {
    return status === 'cancelled' ? statusMap.cancelled : statusMap.failed;
  }
  if (isComplete) {
    return statusMap.succeeded;
  }
  if (isLoading) {
    return { label: t.jobs.connectingBadge, variant: 'info' };
  }
  if (status) {
    return statusMap[status];
  }
  return { label: t.jobs.waitingBadge, variant: 'neutral' };
}

export function QuantizationJobPanel({ jobId, stream }: QuantizationJobPanelProps) {
  const t = useT();

  if (stream.isEmpty || !jobId) {
    return (
      <section
        aria-labelledby="quant-job-heading"
        className="rounded-panel border border-border bg-surface p-5"
      >
        <div className="flex items-start gap-3">
          <Clock className="mt-0.5 h-5 w-5 shrink-0 text-muted" aria-hidden="true" />
          <div className="min-w-0">
            <h2 id="quant-job-heading" className="text-[15px] font-semibold text-ink">
              {t.quantization.jobHeading}
            </h2>
            <p className="mt-1 text-xs text-muted">{t.quantization.jobEmpty}</p>
          </div>
        </div>
      </section>
    );
  }

  const badge = resolveStatusBadge(
    stream.status,
    stream.isLoading,
    stream.isComplete,
    stream.isError,
    t,
  );
  const clampedProgress = Math.min(100, Math.max(0, Math.round(stream.progress)));
  const indicatorClassName = stream.isError
    ? 'bg-danger'
    : stream.isComplete
      ? 'bg-ok'
      : 'bg-accent';

  return (
    <section
      aria-labelledby="quant-job-heading"
      aria-live="polite"
      className="space-y-4 rounded-panel border border-border bg-surface p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 id="quant-job-heading" className="text-[15px] font-semibold text-ink">
            {t.quantization.jobHeading}
          </h2>
          <p className="mt-1 truncate font-mono text-xs text-muted" translate="no">
            {t.quantization.jobIdLabel}: {jobId}
          </p>
        </div>

        <Badge variant={badge.variant}>
          {stream.isLoading ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin motion-reduce:animate-none" aria-hidden="true" />
          ) : stream.isComplete ? (
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
          ) : stream.isError ? (
            <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
          ) : null}
          <span>{badge.label}</span>
        </Badge>
      </div>

      {stream.isLoading ? (
        <div
          role="status"
          className="rounded-field border border-border bg-page px-4 py-3 text-xs text-muted"
        >
          {t.jobs.connectingStream}
        </div>
      ) : null}

      <div className="space-y-2">
        <div className="flex items-center justify-between gap-2 text-xs">
          <span className="text-muted">{t.jobs.completionLabel}</span>
          <span className="font-mono font-semibold tabular-nums text-ink">{clampedProgress}%</span>
        </div>
        <Progress
          value={clampedProgress}
          label={t.jobs.progressLabel}
          indicatorClassName={indicatorClassName}
        />
        {stream.message ? (
          <p className="break-words text-xs text-muted">{stream.message}</p>
        ) : null}
      </div>

      {stream.isError && stream.error ? (
        <div
          role="alert"
          className="space-y-1 rounded-field border border-bannerErrorBorder bg-bannerErrorBg px-4 py-3 text-xs text-bannerErrorTitle"
        >
          <p className="font-medium text-ink">{stream.error.message}</p>
          {stream.error.code ? (
            <p className="font-mono text-[11px] text-bannerErrorTitle">
              {t.quantization.errorCodeLabel}: <code translate="no">{stream.error.code}</code>
            </p>
          ) : null}
          {stream.serverErrorMessage && stream.serverErrorMessage !== stream.error.message ? (
            <p className="break-words text-bannerErrorTitle">{stream.serverErrorMessage}</p>
          ) : null}
        </div>
      ) : null}

      <div className="space-y-2">
        <div className="flex items-center gap-1.5 text-xs font-medium text-muted">
          <Terminal className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
          <span>{t.quantization.logsHeading}</span>
        </div>
        {stream.logs.length === 0 ? (
          <p className="rounded-field border border-border bg-page px-3.5 py-2.5 font-mono text-xs text-faint">
            {stream.isComplete || stream.isError
              ? t.quantization.logsEmpty
              : t.quantization.logsWaiting}
          </p>
        ) : (
          <ol className="max-h-56 space-y-1 overflow-y-auto rounded-field border border-border bg-page p-3 font-mono text-xs text-ink">
            {stream.logs.map((entry) => (
              <li key={entry.seq} translate="no" className="break-words">
                {entry.line}
              </li>
            ))}
          </ol>
        )}
      </div>
    </section>
  );
}
