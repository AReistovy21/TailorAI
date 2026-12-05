import { useMemo } from 'react';
import { useSearchParams } from 'react-router-dom';
import type { UseJobStreamResult } from '@/features/jobs/hooks/useJobStream';
import { useLanguage } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { startVerification, startVerifiedGeneration } from '../api';
import { useSandboxStatus } from '../hooks/useSandboxStatus';
import { useVerificationJob } from '../hooks/useVerificationJob';
import { useVerificationSetup } from '../hooks/useVerificationSetup';
import { getVerificationCopy } from '../i18n';
import { SandboxStatusBanner } from './SandboxStatusBanner';
import { VerificationForm } from './VerificationForm';
import { VerificationResultsPanel } from './VerificationResultsPanel';
import { VerifiedGenerationForm } from './VerifiedGenerationForm';
import { VerifiedGenerationResultsPanel } from './VerifiedGenerationResultsPanel';

type VerificationTab = 'verify' | 'generate';

function isJobActive(
  jobId: string | null,
  cancelledLocally: boolean,
  stream: UseJobStreamResult,
): boolean {
  return (
    jobId !== null &&
    !cancelledLocally &&
    !stream.isComplete &&
    !stream.isError &&
    stream.status !== 'failed' &&
    stream.status !== 'cancelled' &&
    stream.status !== 'succeeded'
  );
}

export interface VerificationPageProps {
  embedded?: boolean;
}

export function VerificationPage({ embedded = false }: VerificationPageProps) {
  const { language } = useLanguage();
  const copy = useMemo(() => getVerificationCopy(language), [language]);
  const [searchParams, setSearchParams] = useSearchParams();

  const activeTab: VerificationTab =
    searchParams.get('vtab') === 'generate' ? 'generate' : 'verify';

  const setup = useVerificationSetup();
  const sandboxState = useSandboxStatus(
    setup.selectedMachineId || undefined,
    setup.machinesReady,
  );

  const verifyJob = useVerificationJob(startVerification, 'verify');
  const generateJob = useVerificationJob(startVerifiedGeneration, 'generate');

  const isVerifyRunning = isJobActive(
    verifyJob.activeJobId,
    verifyJob.cancelledLocally,
    verifyJob.stream,
  );
  const isGenerateRunning = isJobActive(
    generateJob.activeJobId,
    generateJob.cancelledLocally,
    generateJob.stream,
  );

  const handleSelectTab = (tab: VerificationTab) => {
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      if (tab === 'verify') {
        next.delete('vtab');
      } else {
        next.set('vtab', tab);
      }
      return next;
    });
  };

  return (
    <section
      className={cn(
        'relative overflow-hidden',
        embedded ? 'rounded-panel' : 'min-h-[calc(100vh-4rem)]',
      )}
    >
      <div className="quant-glass-blobs" aria-hidden="true">
        <div className="quant-glass-blob -left-16 top-10 h-80 w-80 bg-glowSky opacity-30" />
        <div className="quant-glass-blob left-[30%] top-[38%] h-96 w-96 bg-glowEmerald opacity-25" />
        <div className="quant-glass-blob -right-12 top-16 h-80 w-80 bg-glowRose opacity-25" />
        <div className="quant-glass-blob bottom-10 right-[18%] h-80 w-80 bg-glowIndigo opacity-35" />
      </div>

      <div className="relative z-10 space-y-6">
        <header>
          {embedded ? (
            <h2 className="text-balance text-xl font-semibold tracking-tight text-ink">
              {copy.heading}
            </h2>
          ) : (
            <h1 className="text-balance text-2xl font-semibold tracking-tight text-ink">
              {copy.heading}
            </h1>
          )}
          <p className="mt-1 text-sm text-muted">{copy.subtitle}</p>
        </header>

        <SandboxStatusBanner
          status={sandboxState.status}
          sandbox={sandboxState.sandbox}
          error={sandboxState.error}
          onRetry={sandboxState.refresh}
        />

        <div
          role="tablist"
          aria-label={copy.tabListLabel}
          className="inline-flex rounded-full border border-white/10 bg-surface/80 p-1"
        >
          <button
            type="button"
            role="tab"
            id="tab-verify"
            aria-selected={activeTab === 'verify'}
            aria-controls="panel-verify"
            onClick={() => handleSelectTab('verify')}
            className={cn(
              'rounded-full px-4 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              activeTab === 'verify' ? 'bg-accent text-page' : 'text-muted hover:text-ink',
            )}
          >
            {copy.verifyTabLabel}
          </button>
          <button
            type="button"
            role="tab"
            id="tab-generate"
            aria-selected={activeTab === 'generate'}
            aria-controls="panel-generate"
            onClick={() => handleSelectTab('generate')}
            className={cn(
              'rounded-full px-4 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              activeTab === 'generate' ? 'bg-accent text-page' : 'text-muted hover:text-ink',
            )}
          >
            {copy.generateTabLabel}
          </button>
        </div>

        {activeTab === 'verify' ? (
          <div
            role="tabpanel"
            id="panel-verify"
            aria-labelledby="tab-verify"
            className="grid gap-6 lg:grid-cols-12"
          >
            <div className="lg:col-span-5">
              <VerificationForm
                machines={setup.machines}
                machinesAvailable={setup.machinesAvailable}
                selectedMachineId={setup.selectedMachineId}
                onMachineChange={setup.setSelectedMachineId}
                sandboxGatesAllowed={sandboxState.sandboxGatesAllowed}
                isSubmitting={verifyJob.isSubmitting}
                isJobRunning={isVerifyRunning}
                submitError={verifyJob.submitError}
                validationErrors={verifyJob.validationErrors}
                onSubmitVerification={verifyJob.submit}
              />
            </div>

            <div className="lg:col-span-7">
              <VerificationResultsPanel
                jobId={verifyJob.activeJobId}
                stream={verifyJob.stream}
                isCancelling={verifyJob.isCancelling}
                cancelledLocally={verifyJob.cancelledLocally}
                cancelError={verifyJob.cancelError}
                onCancelJob={verifyJob.cancelActiveJob}
              />
            </div>
          </div>
        ) : (
          <div
            role="tabpanel"
            id="panel-generate"
            aria-labelledby="tab-generate"
            className="grid gap-6 lg:grid-cols-12"
          >
            <div className="lg:col-span-5">
              <VerifiedGenerationForm
                loadStatus={setup.loadStatus}
                loadError={setup.loadError}
                onReloadSetup={setup.reload}
                machines={setup.machines}
                machinesAvailable={setup.machinesAvailable}
                selectedMachineId={setup.selectedMachineId}
                onMachineChange={setup.setSelectedMachineId}
                engines={setup.engines}
                downloads={setup.downloads}
                sandboxGatesAllowed={sandboxState.sandboxGatesAllowed}
                isSubmitting={generateJob.isSubmitting}
                isJobRunning={isGenerateRunning}
                submitError={generateJob.submitError}
                validationErrors={generateJob.validationErrors}
                onSubmitGeneration={generateJob.submit}
              />
            </div>

            <div className="lg:col-span-7">
              <VerifiedGenerationResultsPanel
                jobId={generateJob.activeJobId}
                stream={generateJob.stream}
                isCancelling={generateJob.isCancelling}
                cancelledLocally={generateJob.cancelledLocally}
                cancelError={generateJob.cancelError}
                onCancelJob={generateJob.cancelActiveJob}
              />
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
