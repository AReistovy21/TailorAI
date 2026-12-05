import { AlertCircle, ChevronDown, ChevronUp, RefreshCw } from 'lucide-react';
import { useState } from 'react';
import { GLASS_INSET_CLASS, GlassPanel } from '@/components/ui/GlassPanel';
import { StatusPill } from '@/components/ui/StatusPill';
import type { Machine } from '@/features/machines/schemas';
import { cn } from '@/lib/utils';
import { formatArtifactDate, formatDurationSeconds, formatLoss } from '../format';
import type { RunsLoadStatus } from '../hooks/useTrainingRuns';
import type { TrainingErrorState } from '../hooks/useTrainingSetup';
import { useTrainingT } from '../i18n';
import type { TrainingRun } from '../schemas';

export interface TrainingRunsPanelProps {
  runs: TrainingRun[];
  total: number;
  offset: number;
  pageSize: number;
  status: RunsLoadStatus;
  isRefreshing: boolean;
  error: TrainingErrorState | null;
  machines: Machine[];
  selectedRunId: string | null;
  onPageChange: (nextOffset: number) => void;
  onRetry: () => Promise<void>;
  onInspectRun: (runId: string) => Promise<void>;
}

function resolveMachineLabel(
  machineId: string,
  machines: Machine[],
  localFallback: string,
): string {
  const matched = machines.find((machine) => machine.id === machineId);
  if (matched) {
    return matched.isLocal ? localFallback : matched.name;
  }
  if (machineId === '00000000-0000-0000-0000-000000000001') {
    return localFallback;
  }
  return machineId.slice(0, 8);
}

export function TrainingRunsPanel({
  runs,
  total,
  offset,
  pageSize,
  status,
  isRefreshing,
  error,
  machines,
  selectedRunId,
  onPageChange,
  onRetry,
  onInspectRun,
}: TrainingRunsPanelProps) {
  const { language, t, tt } = useTrainingT();
  const [isOpen, setIsOpen] = useState(true);

  const hasRuns = status === 'ready' && runs.length > 0;
  const rangeStart = offset + 1;
  const rangeEnd = Math.min(offset + runs.length, total);

  return (
    <GlassPanel aria-labelledby="training-runs-heading" className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2
            id="training-runs-heading"
            className="text-[17px] font-semibold tracking-tight text-ink"
          >
            {tt.runs.heading}
          </h2>
          <p className="mt-0.5 text-xs text-muted">{tt.runs.subtitle}</p>
        </div>

        <button
          type="button"
          aria-expanded={isOpen}
          aria-controls="training-runs-body"
          onClick={() => setIsOpen((prev) => !prev)}
          className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          <span>{isOpen ? tt.runs.hideButton : tt.runs.showButton}</span>
          {isOpen ? (
            <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
          ) : (
            <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
          )}
        </button>
      </div>

      {isOpen ? (
        <div
          id="training-runs-body"
          aria-busy={status === 'loading' || isRefreshing}
          className="space-y-3"
        >
          {status === 'loading' ? (
            <div className={cn(GLASS_INSET_CLASS, 'p-4 text-xs text-muted')}>
              {tt.runs.loading}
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
              <p className="text-sm font-semibold text-ink">{tt.runs.emptyTitle}</p>
              <p className="text-xs text-muted">{tt.runs.emptyDescription}</p>
            </div>
          ) : null}

          {hasRuns ? (
            <>
              <ul className="space-y-2.5">
                {runs.map((run) => {
                  const isSelected = selectedRunId === run.id;
                  const machineLabel = resolveMachineLabel(
                    run.machineId,
                    machines,
                    tt.runs.localMachineShort,
                  );

                  return (
                    <li
                      key={run.id}
                      className={cn(
                        GLASS_INSET_CLASS,
                        'flex flex-wrap items-center justify-between gap-3 px-4 py-3',
                        isSelected && 'border-accent/60 bg-accent/[0.05]',
                      )}
                    >
                      <div className="min-w-0 flex-1 basis-56 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <StatusPill status={run.status} />
                          <span translate="no" className="truncate text-xs font-semibold text-ink">
                            {run.baseModel}
                          </span>
                        </div>
                        <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 font-mono text-[11px] tabular-nums text-muted">
                          <span translate="no">{run.params.method}</span>
                          <span aria-hidden="true">·</span>
                          <span>
                            r={run.params.rank} alpha={run.params.alpha}
                          </span>
                          <span aria-hidden="true">·</span>
                          <span>{machineLabel}</span>
                          {run.finalLoss !== null ? (
                            <>
                              <span aria-hidden="true">·</span>
                              <span>
                                loss {formatLoss(run.finalLoss, language, t.common.notAvailableShort)}
                              </span>
                            </>
                          ) : null}
                        </div>
                      </div>

                      <div className="flex items-center gap-3 text-xs text-muted">
                        <span className="hidden font-mono tabular-nums sm:inline">
                          {formatDurationSeconds(run.durationSeconds, t)}
                        </span>
                        <span className="hidden tabular-nums sm:inline">
                          {formatArtifactDate(run.createdAt, language, t)}
                        </span>
                        <button
                          type="button"
                          onClick={() => void onInspectRun(run.id)}
                          className="rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                        >
                          {tt.runs.inspectButton}
                        </button>
                      </div>
                    </li>
                  );
                })}
              </ul>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-1 text-xs text-muted">
                <span className="font-mono tabular-nums">
                  {rangeStart}-{rangeEnd} {tt.runs.rangeOf} {total}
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
