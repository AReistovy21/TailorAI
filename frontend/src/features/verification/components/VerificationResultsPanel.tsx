import { AlertCircle, CheckCircle2, XCircle } from 'lucide-react';
import { useMemo } from 'react';
import { GLASS_INSET_CLASS, GlassPanel } from '@/components/ui/GlassPanel';
import { StatusPill } from '@/components/ui/StatusPill';
import { JobProgressCard } from '@/features/jobs/components/JobProgressCard';
import type { UseJobStreamResult } from '@/features/jobs/hooks/useJobStream';
import { useLanguage } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { parseVerificationLogs } from '../api';
import { getVerificationCopy } from '../i18n';
import type { VerificationGate } from '../schemas';

export interface VerificationResultsPanelProps {
  jobId: string | null;
  stream: UseJobStreamResult;
  isCancelling: boolean;
  cancelledLocally: boolean;
  cancelError: string | null;
  onCancelJob: () => Promise<void>;
}

export function VerificationResultsPanel({
  jobId,
  stream,
  isCancelling,
  cancelledLocally,
  cancelError,
  onCancelJob,
}: VerificationResultsPanelProps) {
  const { language } = useLanguage();
  const copy = useMemo(() => getVerificationCopy(language), [language]);

  const parsed = useMemo(() => parseVerificationLogs(stream.logs), [stream.logs]);

  const canCancel =
    jobId !== null &&
    !cancelledLocally &&
    !stream.isComplete &&
    !stream.isError &&
    stream.status !== 'succeeded' &&
    stream.status !== 'failed' &&
    stream.status !== 'cancelled';

  const gateLabels: Record<VerificationGate, string> = {
    syntax: copy.gates.syntaxLabel,
    lint: copy.gates.lintLabel,
    execute: copy.gates.executeLabel,
  };

  return (
    <div className="space-y-4">
      <JobProgressCard
        jobId={jobId}
        status={cancelledLocally ? 'cancelled' : stream.status}
        progress={stream.progress}
        message={stream.message}
        bytesPerSecond={stream.bytesPerSecond}
        etaSeconds={stream.etaSeconds}
        error={stream.error}
        isLoading={stream.isLoading}
        isComplete={stream.isComplete}
        isError={stream.isError}
        isEmpty={stream.isEmpty}
      />

      {canCancel ? (
        <div className="flex justify-end">
          <button
            type="button"
            disabled={isCancelling}
            onClick={() => void onCancelJob()}
            className="rounded-full border border-rose-400/45 bg-rose-500/10 px-3.5 py-1.5 text-xs font-medium text-rose-300 transition-colors hover:bg-rose-500/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            {isCancelling ? copy.verifyResults.cancellingButton : copy.verifyResults.cancelButton}
          </button>
        </div>
      ) : null}

      {cancelError ? (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-2.5 text-xs text-bannerErrorTitle"
        >
          <AlertCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
          <span>{cancelError}</span>
        </div>
      ) : null}

      {stream.isEmpty ? (
        <GlassPanel>
          <h2 className="text-[17px] font-semibold tracking-tight text-ink">
            {copy.verifyResults.emptyHeading}
          </h2>
          <p className="mt-1 text-xs text-muted">{copy.verifyResults.emptyDescription}</p>
        </GlassPanel>
      ) : (
        <GlassPanel aria-live="polite" className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-[17px] font-semibold tracking-tight text-ink">
              {copy.verifyResults.gatesHeading}
            </h2>
            {parsed.done ? (
              <StatusPill
                tone={parsed.done.passed ? 'success' : 'danger'}
                label={parsed.done.passed ? copy.verifyResults.passedPill : copy.verifyResults.failedPill}
              />
            ) : null}
          </div>

          {parsed.done ? (
            <div
              role="status"
              className={cn(
                'flex items-center gap-2 rounded-[14px] border px-3.5 py-2.5 text-xs',
                parsed.done.passed
                  ? 'border-emerald-400/35 bg-emerald-400/10 text-emerald-200'
                  : 'border-bannerErrorBorder bg-bannerErrorBg text-bannerErrorTitle',
              )}
            >
              {parsed.done.passed ? (
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" aria-hidden="true" />
              ) : (
                <XCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
              )}
              <span>
                {parsed.done.passed
                  ? copy.verifyResults.allPassedBanner
                  : copy.verifyResults.failedAtGateBanner.replace(
                      '{gate}',
                      parsed.done.failedGate ? gateLabels[parsed.done.failedGate] : '',
                    )}
              </span>
            </div>
          ) : null}

          {parsed.gates.length === 0 ? (
            <p className={cn(GLASS_INSET_CLASS, 'px-3.5 py-3 text-xs text-muted')}>
              {copy.verifyResults.waitingLogs}
            </p>
          ) : (
            <ul className="space-y-3">
              {parsed.gates.map((item) => (
                <li
                  key={item.gate}
                  className={cn(GLASS_INSET_CLASS, 'space-y-2 p-3.5')}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-ink">
                      {gateLabels[item.gate]}
                    </span>
                    <StatusPill
                      tone={item.passed ? 'success' : 'danger'}
                      label={item.passed ? copy.verifyResults.passedPill : copy.verifyResults.failedPill}
                    />
                  </div>
                  <pre
                    translate="no"
                    className="max-h-48 overflow-auto whitespace-pre-wrap break-words font-mono text-[11.5px] text-ink/90"
                  >
                    {item.message.length > 0 ? item.message : copy.verifyResults.noOutput}
                  </pre>
                </li>
              ))}
            </ul>
          )}
        </GlassPanel>
      )}
    </div>
  );
}
