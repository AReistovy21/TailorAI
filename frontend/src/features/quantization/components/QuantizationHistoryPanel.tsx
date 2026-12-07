import { AlertCircle, ChevronDown, ChevronRight, ChevronUp, RefreshCw } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useJobStream } from '@/features/jobs/hooks/useJobStream';
import type { Machine, MachineTarget } from '@/features/machines/schemas';
import { useLanguage } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import {
  formatArtifactDate,
  formatDurationSeconds,
  shortenHashCompact,
} from '../format';
import type { HistoryErrorState, HistoryLoadStatus } from '../hooks/useQuantizationHistory';
import type { QuantizationRun } from '../schemas';
import { GLASS_INSET_CLASS, GlassPanel } from '@/components/ui/GlassPanel';
import { StatusPill } from '@/components/ui/StatusPill';

const HISTORY_COLLAPSE_KEY = 'tailorai.quantization.historyExpanded';

function readInitialExpanded(): boolean {
  try {
    const stored = window.localStorage.getItem(HISTORY_COLLAPSE_KEY);
    return stored === null ? true : stored === 'true';
  } catch {
    return true;
  }
}

export interface QuantizationHistoryPanelProps {
  runs: QuantizationRun[];
  total: number;
  offset: number;
  pageSize: number;
  status: HistoryLoadStatus;
  isRefreshing?: boolean;
  error: HistoryErrorState | null;
  machines: Machine[];
  targets?: MachineTarget[];
  onPageChange: (nextOffset: number) => void;
  onRetry: () => Promise<void>;
  onSelectArtifact?: (artifactId: string) => void;
}

function HistoryRunLogBox({ jobId }: { jobId: string }) {
  const { t } = useLanguage();
  const stream = useJobStream(jobId);

  if (stream.isLoading && stream.logs.length === 0) {
    return (
      <p className={cn(GLASS_INSET_CLASS, 'px-3.5 py-2.5 font-mono text-xs text-muted')}>
        {t.quantization.historyLoadingLog}
      </p>
    );
  }

  if (stream.logs.length === 0) {
    return (
      <p className={cn(GLASS_INSET_CLASS, 'px-3.5 py-2.5 font-mono text-xs text-faint')}>
        {t.quantization.historyLogEmpty}
      </p>
    );
  }

  return (
    <ol
      className={cn(
        GLASS_INSET_CLASS,
        'max-h-48 space-y-1 overflow-y-auto border-accent/30 p-3 font-mono text-xs text-ink/90',
      )}
    >
      {stream.logs.map((entry) => (
        <li key={entry.seq} translate="no" className="break-words">
          {entry.line}
        </li>
      ))}
    </ol>
  );
}

function resolveMachineLabel(
  machineId: string,
  machines: Machine[],
  targets: MachineTarget[],
  localFallback: string,
  colabFallback: string,
): string {
  const matchedTarget = targets.find((target) => target.machineId === machineId);
  if (matchedTarget) {
    if (matchedTarget.kind === 'local') {
      return localFallback;
    }
    if (matchedTarget.kind === 'colab') {
      return colabFallback;
    }
    return matchedTarget.name;
  }
  const matched = machines.find((machine) => machine.id === machineId);
  if (matched) {
    return matched.isLocal ? localFallback : matched.name;
  }
  if (machineId === '00000000-0000-0000-0000-000000000001') {
    return localFallback;
  }
  if (machineId === '00000000-0000-0000-0000-0000000000c1') {
    return colabFallback;
  }
  return machineId.slice(0, 8);
}

function HistoryRow({
  run,
  machines,
  targets,
  onSelectArtifact,
}: {
  run: QuantizationRun;
  machines: Machine[];
  targets: MachineTarget[];
  onSelectArtifact?: (artifactId: string) => void;
}) {
  const { language, t } = useLanguage();
  const [isExpanded, setIsExpanded] = useState(false);
  const [isLogOpen, setIsLogOpen] = useState(false);
  const detailId = `history-row-detail-${run.id}`;
  const machineLabel = resolveMachineLabel(
    run.machineId,
    machines,
    targets,
    t.quantization.localMachineShort,
    t.quantization.colabTargetOption,
  );

  return (
    <li
      className={cn(
        GLASS_INSET_CLASS,
        'overflow-hidden transition-colors',
        isExpanded && 'border-accent/40 bg-accent/[0.04]',
      )}
    >
      <button
        type="button"
        aria-expanded={isExpanded}
        aria-controls={detailId}
        onClick={() => setIsExpanded((prev) => !prev)}
        className="flex w-full flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3 text-left transition-colors hover:bg-white/[0.03] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent"
      >
        <div className="flex min-w-0 flex-1 basis-64 items-start gap-2.5 sm:items-center">
          {isExpanded ? (
            <ChevronUp
              className="mt-0.5 h-3.5 w-3.5 shrink-0 text-muted sm:mt-0"
              aria-hidden="true"
            />
          ) : (
            <ChevronRight
              className="mt-0.5 h-3.5 w-3.5 shrink-0 text-muted sm:mt-0"
              aria-hidden="true"
            />
          )}
          <StatusPill status={run.status} />
          <div
            translate="no"
            className="flex min-w-0 flex-wrap items-center gap-x-1.5 gap-y-0.5 text-xs font-semibold text-ink"
          >
            <span className="[overflow-wrap:anywhere]">{run.sourceModel}</span>
            <span aria-hidden="true" className="text-muted">
              ·
            </span>
            <span className="whitespace-nowrap">
              {run.method} {run.format}
            </span>
            <span aria-hidden="true" className="text-muted">
              ·
            </span>
            <span className="whitespace-nowrap">{run.engine}</span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 pl-6 text-xs text-muted sm:pl-0">
          <span className="whitespace-nowrap">{machineLabel}</span>
          <span className="whitespace-nowrap font-mono tabular-nums">
            {formatDurationSeconds(run.durationSeconds, t)}
          </span>
          <span className="whitespace-nowrap tabular-nums">
            {formatArtifactDate(run.createdAt, language, t)}
          </span>
        </div>
      </button>

      {isExpanded ? (
        <div id={detailId} className="space-y-3 border-t border-white/10 px-4 py-3 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-3 text-muted">
              <span>
                {t.quantization.historyRecipeHashLabel}{' '}
                <code translate="no" title={run.recipeHash} className="font-mono text-ink">
                  {shortenHashCompact(run.recipeHash, t)}
                </code>
              </span>
              <span aria-hidden="true">·</span>
              <span>
                {t.quantization.historyCalibrationLabel}:{' '}
                <span translate="no" className="text-ink">
                  {run.calibrationDataset ?? t.quantization.historyCalibrationNone}
                </span>
              </span>
              {run.artifactId ? (
                <>
                  <span aria-hidden="true">·</span>
                  <a
                    href={`#artifact-${run.artifactId}`}
                    onClick={() => onSelectArtifact?.(run.artifactId!)}
                    className="font-medium text-accent hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  >
                    {t.quantization.historyArtifactLink}
                  </a>
                </>
              ) : null}
            </div>

            <button
              type="button"
              onClick={() => setIsLogOpen((prev) => !prev)}
              className="rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {isLogOpen ? t.quantization.hideFullLogButton : t.quantization.historyOpenFullLog}
            </button>
          </div>

          {run.status === 'failed' && (run.message || run.errorCode) ? (
            <p className="break-words text-xs text-rose-300">
              {run.errorCode ? <code translate="no">{run.errorCode}: </code> : null}
              {run.message}
            </p>
          ) : null}

          {isLogOpen ? <HistoryRunLogBox jobId={run.jobId} /> : null}
        </div>
      ) : null}
    </li>
  );
}

export function QuantizationHistoryPanel({
  runs,
  total,
  offset,
  pageSize,
  status,
  isRefreshing = false,
  error,
  machines,
  targets = [],
  onPageChange,
  onRetry,
  onSelectArtifact,
}: QuantizationHistoryPanelProps) {
  const { t } = useLanguage();
  const [isOpen, setIsOpen] = useState<boolean>(() => readInitialExpanded());

  useEffect(() => {
    try {
      window.localStorage.setItem(HISTORY_COLLAPSE_KEY, String(isOpen));
    } catch {
      // Storage may be unavailable in restricted contexts.
    }
  }, [isOpen]);

  const hasRuns = status === 'ready' && runs.length > 0;
  const rangeStart = offset + 1;
  const rangeEnd = Math.min(offset + runs.length, total);

  return (
    <GlassPanel aria-labelledby="quant-history-heading" className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2
            id="quant-history-heading"
            className="text-[17px] font-semibold tracking-tight text-ink"
          >
            {t.quantization.historyHeading}
          </h2>
          <p className="mt-0.5 text-xs text-muted">{t.quantization.historySubtitle}</p>
        </div>

        <button
          type="button"
          aria-expanded={isOpen}
          aria-controls="quant-history-body"
          onClick={() => setIsOpen((prev) => !prev)}
          className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          <span>{isOpen ? t.quantization.historyHide : t.quantization.historyShow}</span>
          {isOpen ? (
            <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
          ) : (
            <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
          )}
        </button>
      </div>

      {isOpen ? (
        <div
          id="quant-history-body"
          aria-busy={status === 'loading' || isRefreshing}
          className="space-y-3"
        >
          {status === 'loading' ? (
            <div className={cn(GLASS_INSET_CLASS, 'p-4 text-xs text-muted')}>
              {t.quantization.historyLoading}
            </div>
          ) : null}

          {status === 'error' && error ? (
            <div
              role="alert"
              className="flex flex-wrap items-center justify-between gap-3 rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg p-4 text-xs text-bannerErrorTitle"
            >
              <div className="flex items-start gap-2">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
                <div className="space-y-0.5">
                  <p className="font-medium text-ink">{error.message}</p>
                  {error.code ? (
                    <code translate="no" className="font-mono text-[11px] text-bannerErrorTitle">
                      {error.code}
                    </code>
                  ) : null}
                </div>
              </div>
              <button
                type="button"
                onClick={() => void onRetry()}
                className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{t.common.retry}</span>
              </button>
            </div>
          ) : null}

          {status === 'ready' && runs.length === 0 ? (
            <div className="space-y-1 py-2">
              <p className="text-sm font-semibold text-ink">{t.quantization.historyEmptyTitle}</p>
              <p className="text-xs text-muted">{t.quantization.historyEmpty}</p>
            </div>
          ) : null}

          {hasRuns ? (
            <>
              <ul className="space-y-2.5">
                {runs.map((run) => (
                  <HistoryRow
                    key={run.id}
                    run={run}
                    machines={machines}
                    targets={targets}
                    onSelectArtifact={onSelectArtifact}
                  />
                ))}
              </ul>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-1 text-xs text-muted">
                <span className="font-mono tabular-nums">
                  {rangeStart}–{rangeEnd} {t.quantization.rangeOf} {total}
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={offset === 0}
                    onClick={() => onPageChange(Math.max(0, offset - pageSize))}
                    className="rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-45"
                  >
                    {t.common.previous}
                  </button>
                  <button
                    type="button"
                    disabled={offset + runs.length >= total}
                    onClick={() => onPageChange(offset + pageSize)}
                    className="rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-45"
                  >
                    {t.common.next}
                  </button>
                </div>
              </div>
            </>
          ) : null}
        </div>
      ) : null}
    </GlassPanel>
  );
}
