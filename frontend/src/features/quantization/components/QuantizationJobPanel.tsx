import { AlertCircle, Terminal } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Progress } from '@/components/ui/progress';
import type { JobStatus } from '@/features/jobs/api';
import type { UseJobStreamResult } from '@/features/jobs/hooks/useJobStream';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { shortModelName } from '../format';
import type { QuantizationActiveJobMeta } from '../hooks/useQuantizationJob';
import { GLASS_INSET_CLASS, GlassPanel } from '@/components/ui/GlassPanel';
import { StatusPill } from '@/components/ui/StatusPill';

export interface QuantizationJobPanelProps {
  jobId: string | null;
  jobMeta: QuantizationActiveJobMeta | null;
  stream: UseJobStreamResult;
  isCancelling: boolean;
  cancelledLocally: boolean;
  cancelError: string | null;
  onCancelJob: () => Promise<void>;
  onRetryJob: () => Promise<void>;
  onSeeInArtifacts: () => void;
}

function resolveEffectiveStatus(
  stream: UseJobStreamResult,
  cancelledLocally: boolean,
): JobStatus {
  if (cancelledLocally || stream.status === 'cancelled') {
    return 'cancelled';
  }
  if (stream.isError || stream.status === 'failed') {
    return 'failed';
  }
  if (stream.isComplete || stream.status === 'succeeded') {
    return 'succeeded';
  }
  if (stream.status === 'running') {
    return 'running';
  }
  return 'queued';
}

export function QuantizationJobPanel({
  jobId,
  jobMeta,
  stream,
  isCancelling,
  cancelledLocally,
  cancelError,
  onCancelJob,
  onRetryJob,
  onSeeInArtifacts,
}: QuantizationJobPanelProps) {
  const t = useT();
  const [showFailedLog, setShowFailedLog] = useState(false);

  useEffect(() => {
    setShowFailedLog(false);
  }, [jobId]);

  if (stream.isEmpty || !jobId) {
    return (
      <GlassPanel aria-labelledby="quant-job-heading">
        <h2 id="quant-job-heading" className="text-[17px] font-semibold tracking-tight text-ink">
          {t.quantization.jobIdleHeading}
        </h2>
        <p className="mt-1 text-xs text-muted">{t.quantization.jobEmpty}</p>
      </GlassPanel>
    );
  }

  const effectiveStatus = resolveEffectiveStatus(stream, cancelledLocally);
  const canCancel = effectiveStatus === 'queued' || effectiveStatus === 'running';
  const panelHeading = canCancel ? t.quantization.jobHeading : t.quantization.jobLastHeading;
  const clampedProgress = Math.min(100, Math.max(0, Math.round(stream.progress)));

  const subtitle = jobMeta
    ? `${shortModelName(jobMeta.sourceModel)} · ${jobMeta.format} · ${jobMeta.engine}`
    : `${t.quantization.jobIdLabel}: ${jobId}`;

  return (
    <GlassPanel aria-labelledby="quant-job-heading" aria-live="polite" className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 id="quant-job-heading" className="text-[17px] font-semibold tracking-tight text-ink">
            {panelHeading}
          </h2>
          <p className="mt-0.5 truncate text-xs text-muted" translate="no">
            {subtitle}
          </p>
        </div>

        <div className="flex items-center gap-2">
          {canCancel ? (
            <button
              type="button"
              disabled={isCancelling}
              onClick={() => void onCancelJob()}
              className="rounded-full border border-rose-400/45 bg-rose-500/10 px-3 py-1 text-xs font-medium text-rose-300 transition-colors hover:bg-rose-500/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
            >
              {isCancelling ? t.quantization.cancellingJobButton : t.quantization.cancelJobButton}
            </button>
          ) : null}
          <StatusPill status={effectiveStatus} />
        </div>
      </div>

      {cancelError ? (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-2.5 text-xs text-bannerErrorTitle"
        >
          <AlertCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
          <span>{cancelError}</span>
        </div>
      ) : null}

      {effectiveStatus === 'queued' ? (
        <div className="space-y-1.5">
          <p className="text-sm font-semibold text-ink">{t.quantization.queuedTitle}</p>
          <p className="text-xs text-muted">{t.quantization.queuedDescription}</p>
        </div>
      ) : null}

      {effectiveStatus === 'running' ? (
        <div className="space-y-3">
          <div className="space-y-1.5">
            <div className="flex items-center justify-between gap-2 text-xs">
              <span className="text-muted">
                {stream.message ?? (stream.isLoading ? t.jobs.connectingStream : t.jobs.completionLabel)}
              </span>
              <span className="font-mono font-semibold tabular-nums text-ink">
                {clampedProgress}%
              </span>
            </div>
            <Progress
              value={clampedProgress}
              label={t.jobs.progressLabel}
              indicatorClassName="bg-accent"
            />
          </div>

          {stream.logs.length === 0 ? (
            <p className={cn(GLASS_INSET_CLASS, 'px-3.5 py-3 font-mono text-xs text-faint')}>
              {t.quantization.logsWaiting}
            </p>
          ) : (
            <ol
              className={cn(
                GLASS_INSET_CLASS,
                'max-h-56 space-y-1 overflow-y-auto p-3.5 font-mono text-xs text-ink/90',
              )}
            >
              {stream.logs.map((entry) => (
                <li key={entry.seq} translate="no" className="break-words">
                  {entry.line}
                </li>
              ))}
            </ol>
          )}
        </div>
      ) : null}

      {effectiveStatus === 'failed' ? (
        <div className="space-y-3">
          <div role="alert" className="space-y-1">
            <p className="text-sm font-semibold text-ink">{t.quantization.failedTitle}</p>
            <p className="break-words text-xs text-muted">
              {stream.error?.code === 'colab_quota_error'
                ? stream.error.message
                : (stream.serverErrorMessage ?? stream.error?.message ?? t.jobs.genericError)}
            </p>
            {stream.error?.code ? (
              <p className="font-mono text-[11px] text-rose-300">
                {t.quantization.errorCodeLabel}: <code translate="no">{stream.error.code}</code>
              </p>
            ) : null}
            <p className="text-xs text-faint">{t.quantization.failedLogHint}</p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setShowFailedLog((prev) => !prev)}
              className="rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {showFailedLog
                ? t.quantization.hideFullLogButton
                : t.quantization.openFullLogButton}
            </button>
            <button
              type="button"
              onClick={() => void onRetryJob()}
              className="rounded-full bg-accent px-4 py-1.5 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {t.quantization.retryJobButton}
            </button>
          </div>

          {showFailedLog ? (
            <div className="space-y-1.5">
              <div className="flex items-center gap-1.5 text-xs font-medium text-muted">
                <Terminal className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
                <span>{t.quantization.logsHeading}</span>
              </div>
              {stream.logs.length === 0 ? (
                <p className={cn(GLASS_INSET_CLASS, 'px-3.5 py-2.5 font-mono text-xs text-faint')}>
                  {t.quantization.logsEmpty}
                </p>
              ) : (
                <ol
                  className={cn(
                    GLASS_INSET_CLASS,
                    'max-h-56 space-y-1 overflow-y-auto p-3.5 font-mono text-xs text-ink/90',
                  )}
                >
                  {stream.logs.map((entry) => (
                    <li key={entry.seq} translate="no" className="break-words">
                      {entry.line}
                    </li>
                  ))}
                </ol>
              )}
            </div>
          ) : null}
        </div>
      ) : null}

      {effectiveStatus === 'cancelled' ? (
        <div className="space-y-3">
          <div className="space-y-1">
            <p className="text-sm font-semibold text-ink">{t.quantization.cancelledTitle}</p>
            <p className="text-xs text-muted">{t.quantization.cancelledDescription}</p>
          </div>
          <button
            type="button"
            onClick={() => void onRetryJob()}
            className="rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {t.quantization.runAgainButton}
          </button>
        </div>
      ) : null}

      {effectiveStatus === 'succeeded' ? (
        <div className="space-y-3">
          <div className="space-y-1">
            <p className="text-sm font-semibold text-ink">{t.quantization.completedTitle}</p>
            {jobMeta ? (
              <p className="font-mono text-xs text-ink/90" translate="no">
                {shortModelName(jobMeta.sourceModel)} · {jobMeta.format}
              </p>
            ) : null}
            <p className="text-xs text-muted">{t.quantization.completedDescription}</p>
          </div>
          <button
            type="button"
            onClick={onSeeInArtifacts}
            className="rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {t.quantization.seeInArtifactsButton}
          </button>
        </div>
      ) : null}
    </GlassPanel>
  );
}
