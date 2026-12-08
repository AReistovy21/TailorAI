import { AlertCircle, AlertTriangle, Check, Clock, Copy, Package, Terminal, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { GLASS_INSET_CLASS, GlassPanel } from '@/components/ui/GlassPanel';
import { StatusPill } from '@/components/ui/StatusPill';
import { JobProgressCard } from '@/features/jobs/components/JobProgressCard';
import { useJobStream, type UseJobStreamResult } from '@/features/jobs/hooks/useJobStream';
import type { Artifact } from '@/features/quantization/schemas';
import { cn } from '@/lib/utils';
import {
  COLAB_LONG_RUN_CRITICAL_SECONDS,
  COLAB_LONG_RUN_WARNING_SECONDS,
  COLAB_MACHINE_ID,
} from '../constants';
import {
  extractLatestElapsedSeconds,
  formatArtifactDate,
  formatBytes,
  formatDurationSeconds,
  formatElapsedCompact,
  formatLoss,
  formatTrainingLogLine,
  shortenHashCompact,
} from '../format';
import type { ActiveTrainingJobMeta } from '../hooks/useTrainingJob';
import type { RunDetailStatus } from '../hooks/useTrainingRuns';
import type { TrainingErrorState } from '../hooks/useTrainingSetup';
import { resolveTrainingErrorCodeMessage, useTrainingT } from '../i18n';
import type { TrainingRun } from '../schemas';

export interface TrainingJobDetailPanelProps {
  jobId: string | null;
  jobMeta: ActiveTrainingJobMeta | null;
  activeRun?: TrainingRun | null;
  stream: UseJobStreamResult;
  isCancelling: boolean;
  cancelledLocally: boolean;
  cancelError: string | null;
  onCancelJob: () => Promise<void>;
  selectedRun: TrainingRun | null;
  detailStatus: RunDetailStatus;
  detailError: TrainingErrorState | null;
  artifactsById: Record<string, Artifact>;
  onCloseDetail: () => void;
}

function RunLogsSection({ jobId }: { jobId: string }) {
  const { tt } = useTrainingT();
  const stream = useJobStream(jobId);

  if (stream.isLoading && stream.logs.length === 0) {
    return (
      <p className={cn(GLASS_INSET_CLASS, 'px-3.5 py-2.5 font-mono text-xs text-muted')}>
        {tt.runs.logsLoading}
      </p>
    );
  }

  if (stream.logs.length === 0) {
    return (
      <p className={cn(GLASS_INSET_CLASS, 'px-3.5 py-2.5 font-mono text-xs text-faint')}>
        {tt.runs.logsEmpty}
      </p>
    );
  }

  return (
    <ol
      className={cn(
        GLASS_INSET_CLASS,
        'max-h-48 space-y-1 overflow-y-auto p-3.5 font-mono text-xs text-ink/90',
      )}
    >
      {stream.logs.map((entry) => (
        <li key={entry.seq} translate="no" className="break-words tabular-nums">
          {formatTrainingLogLine(entry.line, tt)}
        </li>
      ))}
    </ol>
  );
}

function AdapterArtifactCard({
  artifactId,
  artifact,
}: {
  artifactId: string;
  artifact: Artifact | undefined;
}) {
  const { language, t, tt } = useTrainingT();
  const [copied, setCopied] = useState(false);
  const copyTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (copyTimerRef.current !== null) {
        window.clearTimeout(copyTimerRef.current);
      }
    };
  }, []);

  const handleCopy = async () => {
    if (!artifact) {
      return;
    }
    try {
      await navigator.clipboard?.writeText(artifact.sha256);
      setCopied(true);
      if (copyTimerRef.current !== null) {
        window.clearTimeout(copyTimerRef.current);
      }
      copyTimerRef.current = window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div className={cn(GLASS_INSET_CLASS, 'space-y-2.5 border-emerald-400/30 p-4')}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Package className="h-4 w-4 text-emerald-400" aria-hidden="true" />
          <h4 className="text-xs font-semibold text-ink">{tt.runs.artifactHeading}</h4>
          {artifact?.isFolder ? (
            <span className="rounded-full border border-[#2D364D] bg-[#181D2A] px-2 py-0.5 text-[10.5px] font-medium text-ink/80">
              {tt.runs.artifactFolderBadge}
            </span>
          ) : null}
        </div>
        <Link
          to="/evaluation"
          className="text-xs font-medium text-accent hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          {tt.runs.evaluateLink}
        </Link>
      </div>

      <dl className="grid gap-2 text-xs sm:grid-cols-2">
        <div>
          <dt className="text-[11px] text-muted">{tt.runs.artifactIdLabel}</dt>
          <dd translate="no" className="mt-0.5 break-all font-mono text-ink">
            {artifactId}
          </dd>
        </div>

        {artifact ? (
          <>
            <div>
              <dt className="text-[11px] text-muted">{tt.runs.artifactFormatLabel}</dt>
              <dd translate="no" className="mt-0.5 font-mono text-accent">
                {artifact.format}
              </dd>
            </div>
            <div>
              <dt className="text-[11px] text-muted">{tt.runs.artifactSizeLabel}</dt>
              <dd className="mt-0.5 font-mono tabular-nums text-ink">
                {formatBytes(artifact.sizeBytes, language, t)}
              </dd>
            </div>
            <div>
              <dt className="text-[11px] text-muted">{tt.runs.artifactShaLabel}</dt>
              <dd className="mt-0.5 flex items-center gap-2">
                <code translate="no" title={artifact.sha256} className="font-mono text-ink/85">
                  {shortenHashCompact(artifact.sha256, t)}
                </code>
                <button
                  type="button"
                  aria-label={tt.runs.copyHashAria}
                  onClick={() => void handleCopy()}
                  className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[11px] font-medium text-accent transition-colors hover:bg-accent/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  {copied ? (
                    <Check className="h-3 w-3" aria-hidden="true" />
                  ) : (
                    <Copy className="h-3 w-3" aria-hidden="true" />
                  )}
                  <span>{copied ? tt.runs.copiedHashButton : tt.runs.copyHashButton}</span>
                </button>
              </dd>
            </div>
          </>
        ) : null}
      </dl>
    </div>
  );
}

export function TrainingJobDetailPanel({
  jobId,
  jobMeta,
  activeRun = null,
  stream,
  isCancelling,
  cancelledLocally,
  cancelError,
  onCancelJob,
  selectedRun,
  detailStatus,
  detailError,
  artifactsById,
  onCloseDetail,
}: TrainingJobDetailPanelProps) {
  const { language, t, tt } = useTrainingT();

  const effectiveStatus = cancelledLocally ? 'cancelled' : stream.status;
  const canCancel =
    jobId !== null &&
    !cancelledLocally &&
    (effectiveStatus === 'queued' || effectiveStatus === 'running');
  const matchedRun = activeRun ?? (selectedRun && selectedRun.jobId === jobId ? selectedRun : null);
  const resolvedStreamError = stream.error
    ? (() => {
        const effectiveCode = stream.error.code ?? matchedRun?.errorCode ?? null;
        const knownMessage = resolveTrainingErrorCodeMessage(effectiveCode, t, tt, null);
        const isGenericStreamMsg =
          stream.error.message === t.jobs.genericError || !stream.error.code;
        const effectiveMessage =
          knownMessage ??
          (isGenericStreamMsg && matchedRun?.message
            ? matchedRun.message
            : stream.error.message);
        return {
          code: effectiveCode,
          message: effectiveMessage,
        };
      })()
    : null;
  const isActiveJobLive = effectiveStatus === 'queued' || effectiveStatus === 'running';
  const runMachineId = jobMeta?.machineId ?? matchedRun?.machineId;
  const isColabRun = runMachineId === COLAB_MACHINE_ID;
  const elapsedSeconds = extractLatestElapsedSeconds(stream.logs);
  const showColabElapsedPanel = elapsedSeconds !== null && isColabRun && isActiveJobLive;
  const isCriticalElapsed =
    showColabElapsedPanel && elapsedSeconds >= COLAB_LONG_RUN_CRITICAL_SECONDS;
  const isWarningElapsed =
    showColabElapsedPanel &&
    !isCriticalElapsed &&
    elapsedSeconds >= COLAB_LONG_RUN_WARNING_SECONDS;

  return (
    <div className="space-y-4">
      <div className="space-y-3">
        {jobId ? (
          <div className="flex flex-wrap items-center justify-between gap-2 px-1">
            <div className="min-w-0">
              <p className="text-xs font-semibold text-ink">
                {canCancel ? tt.job.heading : tt.job.lastHeading}
              </p>
              {jobMeta ? (
                <p translate="no" className="truncate font-mono text-[11px] text-muted">
                  {`${jobMeta.baseModel} · ${jobMeta.method} · r=${jobMeta.rank} · alpha=${jobMeta.alpha}`}
                </p>
              ) : null}
            </div>
            {canCancel ? (
              <button
                type="button"
                disabled={isCancelling}
                onClick={() => void onCancelJob()}
                className="rounded-full border border-rose-400/45 bg-rose-500/10 px-3.5 py-1.5 text-xs font-medium text-rose-300 transition-colors hover:bg-rose-500/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
              >
                {isCancelling ? tt.job.cancellingButton : tt.job.cancelButton}
              </button>
            ) : null}
          </div>
        ) : null}

        <JobProgressCard
          jobId={jobId}
          status={effectiveStatus}
          progress={stream.progress}
          message={stream.message}
          bytesPerSecond={stream.bytesPerSecond}
          etaSeconds={stream.etaSeconds}
          error={resolvedStreamError}
          isLoading={stream.isLoading}
          isComplete={stream.isComplete}
          isError={stream.isError}
          isEmpty={stream.isEmpty}
        />

        {showColabElapsedPanel ? (
          <GlassPanel className="space-y-2.5 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="inline-flex items-center gap-1.5 font-medium text-muted">
                <Clock className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
                <span>{tt.job.elapsedLabel}</span>
              </span>
              <span className="font-mono font-semibold tabular-nums text-ink">
                {formatElapsedCompact(elapsedSeconds)}
              </span>
            </div>
            <p className="text-xs text-muted">{tt.job.colabSessionNote}</p>
            {isCriticalElapsed ? (
              <div
                role="alert"
                className="flex items-start gap-2 rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-2.5 text-xs text-bannerErrorTitle"
              >
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
                <span className="font-medium text-ink">{tt.job.colabWarning4h}</span>
              </div>
            ) : isWarningElapsed ? (
              <div
                role="status"
                aria-live="polite"
                className="flex items-start gap-2 rounded-[14px] border border-amber-400/40 bg-amber-500/10 px-3.5 py-2.5 text-xs text-amber-200"
              >
                <AlertTriangle
                  className="mt-0.5 h-4 w-4 shrink-0 text-amber-300"
                  aria-hidden="true"
                />
                <span className="font-medium">{tt.job.colabWarning2h}</span>
              </div>
            ) : null}
          </GlassPanel>
        ) : null}

        {cancelError ? (
          <div
            role="alert"
            className="flex items-center gap-2 rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg px-4 py-3 text-xs text-bannerErrorTitle"
          >
            <AlertCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <span>{cancelError}</span>
          </div>
        ) : null}

        {effectiveStatus === 'cancelled' ? (
          <GlassPanel className="space-y-1 p-4">
            <p className="text-sm font-semibold text-ink">{tt.job.cancelledTitle}</p>
            <p className="text-xs text-muted">{tt.job.cancelledDescription}</p>
          </GlassPanel>
        ) : null}

        {stream.isError &&
        stream.serverErrorMessage &&
        stream.serverErrorMessage !== stream.error?.message ? (
          <div
            role="alert"
            className="rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg px-4 py-3 text-xs text-bannerErrorTitle"
          >
            <p className="break-words">{stream.serverErrorMessage}</p>
          </div>
        ) : null}

        {jobId && (stream.logs.length > 0 || effectiveStatus === 'running') ? (
          <GlassPanel className="space-y-2 p-5">
            <div className="flex items-center gap-1.5 text-xs font-medium text-muted">
              <Terminal className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
              <span>{tt.job.logsHeading}</span>
            </div>
            {stream.logs.length === 0 ? (
              <p className={cn(GLASS_INSET_CLASS, 'px-3.5 py-3 font-mono text-xs text-faint')}>
                {tt.job.logsWaiting}
              </p>
            ) : (
              <ol
                className={cn(
                  GLASS_INSET_CLASS,
                  'max-h-56 space-y-1 overflow-y-auto p-3.5 font-mono text-xs text-ink/90',
                )}
              >
                {stream.logs.map((entry) => (
                  <li key={entry.seq} translate="no" className="break-words tabular-nums">
                    {formatTrainingLogLine(entry.line, tt)}
                  </li>
                ))}
              </ol>
            )}
          </GlassPanel>
        ) : null}
      </div>

      {detailStatus === 'loading' ? (
        <GlassPanel className="text-xs text-muted">{tt.runs.loadingDetail}</GlassPanel>
      ) : null}

      {detailStatus === 'error' && detailError ? (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg p-4 text-xs text-bannerErrorTitle"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
          <div className="space-y-0.5">
            <p className="font-medium text-ink">{detailError.message}</p>
            {detailError.code ? (
              <code translate="no" className="font-mono text-[11px] text-bannerErrorTitle">
                {detailError.code}
              </code>
            ) : null}
          </div>
        </div>
      ) : null}

      {detailStatus === 'ready' && selectedRun ? (
        <GlassPanel aria-labelledby="training-run-detail-heading" className="space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h3
                  id="training-run-detail-heading"
                  className="text-[16px] font-semibold tracking-tight text-ink"
                >
                  {tt.runs.detailHeading}
                </h3>
                <StatusPill status={selectedRun.status} />
              </div>
              <p translate="no" className="mt-0.5 break-all font-mono text-xs text-muted">
                {selectedRun.baseModel}
              </p>
            </div>

            <button
              type="button"
              onClick={onCloseDetail}
              aria-label={tt.runs.closeDetailButton}
              className="inline-flex items-center gap-1 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{tt.runs.closeDetailButton}</span>
            </button>
          </div>

          <dl className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-3">
            <div className={cn(GLASS_INSET_CLASS, 'p-3')}>
              <dt className="text-[11px] text-muted">{tt.runs.paramMethodLabel}</dt>
              <dd translate="no" className="mt-0.5 font-mono font-semibold text-ink">
                {selectedRun.params.method}
              </dd>
            </div>
            <div className={cn(GLASS_INSET_CLASS, 'p-3')}>
              <dt className="text-[11px] text-muted">{tt.runs.paramRankAlphaLabel}</dt>
              <dd className="mt-0.5 font-mono tabular-nums text-ink">
                {selectedRun.params.rank} / {selectedRun.params.alpha}
              </dd>
            </div>
            <div className={cn(GLASS_INSET_CLASS, 'p-3')}>
              <dt className="text-[11px] text-muted">{tt.runs.paramLrLabel}</dt>
              <dd className="mt-0.5 font-mono tabular-nums text-ink">
                {selectedRun.params.learningRate.toExponential(1)}
              </dd>
            </div>
            <div className={cn(GLASS_INSET_CLASS, 'p-3')}>
              <dt className="text-[11px] text-muted">{tt.runs.paramEpochsBatchLabel}</dt>
              <dd className="mt-0.5 font-mono tabular-nums text-ink">
                {selectedRun.params.epochs} / {selectedRun.params.batchSize}
              </dd>
            </div>
            <div className={cn(GLASS_INSET_CLASS, 'p-3')}>
              <dt className="text-[11px] text-muted">{tt.runs.paramSeqStepsLabel}</dt>
              <dd className="mt-0.5 font-mono tabular-nums text-ink">
                {selectedRun.params.maxSeqLength} /{' '}
                {selectedRun.params.maxSteps ?? tt.runs.epochsDecisionLabel}
              </dd>
            </div>
            <div className={cn(GLASS_INSET_CLASS, 'p-3')}>
              <dt className="text-[11px] text-muted">{tt.runs.paramSeedLabel}</dt>
              <dd className="mt-0.5 font-mono tabular-nums text-ink">{selectedRun.params.seed}</dd>
            </div>
            <div className={cn(GLASS_INSET_CLASS, 'p-3')}>
              <dt className="text-[11px] text-muted">{tt.runs.durationLabel}</dt>
              <dd className="mt-0.5 font-mono tabular-nums text-ink">
                {formatDurationSeconds(selectedRun.durationSeconds, t)}
              </dd>
            </div>
            <div className={cn(GLASS_INSET_CLASS, 'p-3')}>
              <dt className="text-[11px] text-muted">{tt.runs.finalLossLabel}</dt>
              <dd className="mt-0.5 font-mono tabular-nums text-ink">
                {formatLoss(selectedRun.finalLoss, language, t.common.notAvailableShort)}
              </dd>
            </div>
            <div className={cn(GLASS_INSET_CLASS, 'p-3')}>
              <dt className="text-[11px] text-muted">{tt.datasets.colCreated}</dt>
              <dd className="mt-0.5 tabular-nums text-ink">
                {formatArtifactDate(selectedRun.createdAt, language, t)}
              </dd>
            </div>
          </dl>

          {selectedRun.status === 'failed' && (selectedRun.errorCode || selectedRun.message) ? (
            <div
              role="alert"
              className="rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg px-4 py-3 text-xs text-rose-300"
            >
              {selectedRun.errorCode ? (
                <code translate="no" className="mr-1.5 font-mono font-semibold">
                  {selectedRun.errorCode}:
                </code>
              ) : null}
              <span className="break-words">
                {resolveTrainingErrorCodeMessage(
                  selectedRun.errorCode,
                  t,
                  tt,
                  selectedRun.message,
                )}
              </span>
            </div>
          ) : null}

          {selectedRun.adapterArtifactId ? (
            <AdapterArtifactCard
              artifactId={selectedRun.adapterArtifactId}
              artifact={artifactsById[selectedRun.adapterArtifactId]}
            />
          ) : (
            <p className="text-xs text-muted">{tt.runs.noArtifactNotice}</p>
          )}

          <div className="space-y-2">
            <div className="flex items-center gap-1.5 text-xs font-medium text-muted">
              <Terminal className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
              <span>{tt.runs.logsHeading}</span>
            </div>
            <RunLogsSection jobId={selectedRun.jobId} />
          </div>
        </GlassPanel>
      ) : null}
    </div>
  );
}
