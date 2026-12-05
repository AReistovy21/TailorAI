import { AlertCircle, Check, CheckCircle2, Copy, XCircle } from 'lucide-react';
import { useMemo, useState } from 'react';
import { GLASS_INSET_CLASS, GlassPanel } from '@/components/ui/GlassPanel';
import { StatusPill } from '@/components/ui/StatusPill';
import { JobProgressCard } from '@/features/jobs/components/JobProgressCard';
import type { UseJobStreamResult } from '@/features/jobs/hooks/useJobStream';
import { useLanguage } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { parseVerifiedGenerationLogs } from '../api';
import { getVerificationCopy } from '../i18n';
import type { VerificationGate } from '../schemas';

export interface VerifiedGenerationResultsPanelProps {
  jobId: string | null;
  stream: UseJobStreamResult;
  isCancelling: boolean;
  cancelledLocally: boolean;
  cancelError: string | null;
  onCancelJob: () => Promise<void>;
}

export function VerifiedGenerationResultsPanel({
  jobId,
  stream,
  isCancelling,
  cancelledLocally,
  cancelError,
  onCancelJob,
}: VerifiedGenerationResultsPanelProps) {
  const { language } = useLanguage();
  const copy = useMemo(() => getVerificationCopy(language), [language]);
  const [copied, setCopied] = useState(false);

  const parsed = useMemo(() => parseVerifiedGenerationLogs(stream.logs), [stream.logs]);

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

  const handleCopyCode = async (code: string) => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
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
            {copy.generateResults.emptyHeading}
          </h2>
          <p className="mt-1 text-xs text-muted">{copy.generateResults.emptyDescription}</p>
        </GlassPanel>
      ) : (
        <div className="space-y-4" aria-live="polite">
          <GlassPanel className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-[17px] font-semibold tracking-tight text-ink">
                {copy.generateResults.attemptsHeading}
              </h2>
              {parsed.done ? (
                <StatusPill
                  tone={parsed.done.passed ? 'success' : 'danger'}
                  label={
                    parsed.done.passed
                      ? copy.generateResults.passedPill
                      : copy.generateResults.failedPill
                  }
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
                  {(parsed.done.passed
                    ? copy.generateResults.summaryPassed
                    : copy.generateResults.summaryFailed
                  ).replace('{attempts}', String(parsed.done.attempts))}
                </span>
              </div>
            ) : null}

            {parsed.attempts.length === 0 ? (
              <p className={cn(GLASS_INSET_CLASS, 'px-3.5 py-3 text-xs text-muted')}>
                {copy.generateResults.waitingAttempts}
              </p>
            ) : (
              <ol
                data-testid="verified-generation-attempts"
                className="space-y-3"
              >
                {parsed.attempts.map((attempt) => {
                  const attemptPassed =
                    attempt.gates.length > 0 && attempt.gates.every((gate) => gate.passed);

                  return (
                    <li
                      key={attempt.attempt}
                      className={cn(GLASS_INSET_CLASS, 'space-y-2.5 p-4')}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2.5">
                          <span className="font-mono text-xs font-semibold tabular-nums text-ink">
                            {copy.generateResults.attemptPrefix} {attempt.attempt}
                          </span>
                          <span className="rounded-full border border-white/10 bg-white/5 px-2.5 py-0.5 font-mono text-[11px] tabular-nums text-muted">
                            {copy.generateResults.temperatureLabel}:{' '}
                            {attempt.temperature.toFixed(2)}
                          </span>
                        </div>
                        <StatusPill
                          tone={attemptPassed ? 'success' : 'danger'}
                          label={
                            attemptPassed
                              ? copy.generateResults.passedPill
                              : copy.generateResults.failedPill
                          }
                        />
                      </div>

                      <ul className="space-y-1.5">
                        {attempt.gates.map((gate) => (
                          <li
                            key={`${attempt.attempt}-${gate.gate}`}
                            className="rounded-lg border border-white/10 bg-page/60 px-3 py-2"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="text-xs font-medium text-ink">
                                {gateLabels[gate.gate]}
                              </span>
                              <StatusPill
                                tone={gate.passed ? 'success' : 'danger'}
                                label={
                                  gate.passed
                                    ? copy.generateResults.passedPill
                                    : copy.generateResults.failedPill
                                }
                              />
                            </div>
                            {gate.message.length > 0 ? (
                              <pre
                                translate="no"
                                className="mt-1.5 max-h-36 overflow-auto whitespace-pre-wrap break-words font-mono text-[11px] text-ink/85"
                              >
                                {gate.message}
                              </pre>
                            ) : null}
                          </li>
                        ))}
                      </ul>
                    </li>
                  );
                })}
              </ol>
            )}
          </GlassPanel>

          {parsed.done ? (
            <GlassPanel className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-[15px] font-semibold tracking-tight text-ink">
                  {copy.generateResults.finalCodeHeading}
                </h3>
                <div className="flex items-center gap-2">
                  {parsed.done.codeTruncated ? (
                    <StatusPill tone="warning" label={copy.generateResults.codeTruncatedBadge} />
                  ) : null}
                  {parsed.done.code.length > 0 ? (
                    <button
                      type="button"
                      onClick={() => void handleCopyCode(parsed.done!.code)}
                      className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                    >
                      {copied ? (
                        <Check className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
                      ) : (
                        <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                      )}
                      <span>
                        {copied
                          ? copy.generateResults.copiedCodeButton
                          : copy.generateResults.copyCodeButton}
                      </span>
                    </button>
                  ) : null}
                </div>
              </div>

              <pre
                translate="no"
                className={cn(
                  GLASS_INSET_CLASS,
                  'max-h-72 overflow-auto whitespace-pre-wrap break-words p-3.5 font-mono text-xs text-ink/90',
                )}
              >
                {parsed.done.code.length > 0 ? parsed.done.code : copy.verifyResults.noOutput}
              </pre>
            </GlassPanel>
          ) : null}
        </div>
      )}
    </div>
  );
}
