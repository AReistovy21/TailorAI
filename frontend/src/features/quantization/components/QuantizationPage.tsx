import { AlertCircle, RefreshCw } from 'lucide-react';
import { useCallback, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ColabErrorToast } from '@/components/ui/ColabErrorToast';
import { GlassPanel } from '@/components/ui/GlassPanel';
import { useColabErrorNotification } from '@/features/machines/hooks/useColabErrorNotification';
import { LayersPage } from '@/features/layers/components/LayersPage';
import { SectionTabs, type SectionTabItem } from '@/components/ui/SectionTabs';
import { useT } from '@/lib/i18n';
import { useArtifacts } from '../hooks/useArtifacts';
import { useQuantizationHistory } from '../hooks/useQuantizationHistory';
import { useQuantizationJob } from '../hooks/useQuantizationJob';
import { useQuantizationSetup } from '../hooks/useQuantizationSetup';
import { ArtifactsListPanel } from './ArtifactsListPanel';
import { QuantizationHistoryPanel } from './QuantizationHistoryPanel';
import { QuantizationJobPanel } from './QuantizationJobPanel';
import { QuantizationRecipeForm } from './QuantizationRecipeForm';

type QuantizationTab = 'quantization' | 'layers';

function QuantizationWorkspace() {
  const t = useT();
  const setup = useQuantizationSetup();
  const artifactsState = useArtifacts();
  const historyState = useQuantizationHistory();
  const [highlightedArtifactId, setHighlightedArtifactId] = useState<string | null>(null);

  const handleJobSucceeded = useCallback(async () => {
    await artifactsState.resetAndRefresh();
  }, [artifactsState]);

  const handleJobFinished = useCallback(async () => {
    await historyState.resetAndRefresh();
  }, [historyState]);

  const job = useQuantizationJob(handleJobSucceeded, handleJobFinished);
  const activeRun = historyState.runs.find((run) => run.jobId === job.activeJobId) ?? null;
  const colabToast = useColabErrorNotification({
    submitErrorCode: job.submitError?.code,
    submitAttempt: job.submitAttempt,
    streamErrorCode: job.stream.error?.code,
    runErrorCode: activeRun?.errorCode,
    jobId: job.activeJobId,
    runId: activeRun?.id,
  });

  const scrollToArtifacts = useCallback((artifactId?: string) => {
    if (artifactId) {
      setHighlightedArtifactId(artifactId);
    }
    const el = document.getElementById('quant-artifacts-panel');
    if (el && typeof el.scrollIntoView === 'function') {
      el.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  }, []);

  const isJobRunning =
    job.activeJobId !== null &&
    !job.cancelledLocally &&
    !job.stream.isComplete &&
    !job.stream.isError &&
    job.stream.status !== 'failed' &&
    job.stream.status !== 'cancelled' &&
    job.stream.status !== 'succeeded';

  const hasFolders = setup.loadStatus === 'ready' && setup.folderDownloads.length > 0;
  const showRecipeForm = hasFolders || setup.colabConnected;

  return (
    <div className="space-y-6">
      <ColabErrorToast
        message={colabToast.notification?.message ?? null}
        code={colabToast.notification?.code ?? null}
        onDismiss={colabToast.dismiss}
        dismissAriaLabel={t.machines.colab.dismissToastAria}
      />

      {setup.loadStatus === 'loading' ? (
        <GlassPanel className="text-sm text-muted">{t.quantization.loadingSetup}</GlassPanel>
      ) : null}

      {setup.loadStatus === 'error' ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-[28px] border border-bannerErrorBorder bg-bannerErrorBg p-6 text-sm text-bannerErrorTitle"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <span>{setup.loadError ?? t.quantization.loadSetupError}</span>
          </div>
          <button
            type="button"
            onClick={() => void setup.reloadSetup()}
            className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.common.retry}</span>
          </button>
        </div>
      ) : null}

      {setup.loadStatus === 'ready' && !showRecipeForm ? (
        <GlassPanel className="space-y-3">
          <div className="space-y-1">
            <h2 className="text-[17px] font-semibold tracking-tight text-ink">
              {t.quantization.emptyFoldersTitle}
            </h2>
            <p className="text-xs text-muted">{t.quantization.emptyFoldersDescription}</p>
          </div>
          <Link
            to="/setup"
            className="inline-flex items-center rounded-full bg-accent px-4 py-2 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {t.quantization.goToModels}
          </Link>
        </GlassPanel>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-12">
        {showRecipeForm ? (
          <div className="lg:col-span-5">
            <QuantizationRecipeForm
              folderDownloads={setup.folderDownloads}
              machines={setup.machines}
              machinesAvailable={setup.machinesAvailable}
              colabConnected={setup.colabConnected}
              onColabNotConnected={setup.markColabNotConnected}
              selectedMachineId={setup.selectedMachineId}
              onMachineChange={setup.setSelectedMachineId}
              engines={setup.engines}
              selectedSourceModel={setup.selectedSourceModel}
              onSourceModelChange={setup.setSelectedSourceModel}
              selectedEngine={setup.selectedEngine}
              onEngineChange={setup.setSelectedEngine}
              gpuArch={setup.gpuArch}
              onGpuArchChange={setup.setGpuArch}
              options={setup.options}
              optionsStatus={setup.optionsStatus}
              optionsError={setup.optionsError}
              onRetryOptions={setup.reloadOptions}
              isSubmitting={job.isSubmitting}
              isJobRunning={isJobRunning}
              submitError={job.submitError}
              validationErrors={job.validationErrors}
              onSubmitRecipe={job.submitRecipe}
            />
          </div>
        ) : null}

        <div className={`space-y-6 ${showRecipeForm ? 'lg:col-span-7' : 'lg:col-span-12'}`}>
          <QuantizationJobPanel
            jobId={job.activeJobId}
            jobMeta={job.activeJobMeta}
            stream={job.stream}
            isCancelling={job.isCancelling}
            cancelledLocally={job.cancelledLocally}
            cancelError={job.cancelError}
            onCancelJob={job.cancelActiveJob}
            onRetryJob={job.retryLastRecipe}
            onSeeInArtifacts={() => scrollToArtifacts()}
          />
          <ArtifactsListPanel
            artifacts={artifactsState.artifacts}
            total={artifactsState.total}
            offset={artifactsState.offset}
            pageSize={artifactsState.pageSize}
            status={artifactsState.status}
            isRefreshing={artifactsState.isRefreshing}
            error={artifactsState.error}
            highlightedArtifactId={highlightedArtifactId}
            onPageChange={artifactsState.setOffset}
            onRetry={artifactsState.refresh}
          />
          <QuantizationHistoryPanel
            runs={historyState.runs}
            total={historyState.total}
            offset={historyState.offset}
            pageSize={historyState.pageSize}
            status={historyState.status}
            isRefreshing={historyState.isRefreshing}
            error={historyState.error}
            machines={setup.machines}
            onPageChange={historyState.setOffset}
            onRetry={historyState.refresh}
            onSelectArtifact={(artifactId) => scrollToArtifacts(artifactId)}
          />
        </div>
      </div>
    </div>
  );
}

export function QuantizationPage() {
  const t = useT();
  const [searchParams, setSearchParams] = useSearchParams();

  const activeTab: QuantizationTab =
    searchParams.get('tab') === 'layers' ? 'layers' : 'quantization';

  const selectTab = useCallback(
    (tab: QuantizationTab) => {
      const next = new URLSearchParams(searchParams);
      if (tab === 'layers') {
        next.set('tab', 'layers');
      } else {
        next.delete('tab');
      }
      setSearchParams(next);
    },
    [searchParams, setSearchParams],
  );

  const tabs: readonly SectionTabItem<QuantizationTab>[] = [
    { id: 'quantization', label: t.quantization.tabQuantization },
    { id: 'layers', label: t.quantization.tabLayers },
  ];

  return (
    <section className="relative min-h-[calc(100vh-4rem)] overflow-hidden">
      <div className="quant-glass-blobs quant-glass-blobs--page" aria-hidden="true">
        <div className="quant-glass-blob -left-16 top-10 h-80 w-80 bg-glowSky opacity-30" />
        <div className="quant-glass-blob left-[30%] top-[38%] h-96 w-96 bg-glowEmerald opacity-25" />
        <div className="quant-glass-blob -right-12 top-16 h-80 w-80 bg-glowRose opacity-25" />
        <div className="quant-glass-blob bottom-10 right-[18%] h-80 w-80 bg-glowIndigo opacity-35" />
      </div>

      <div className="relative z-10 space-y-6">
        <header className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-balance text-2xl font-semibold tracking-tight text-ink">
              {t.quantization.heading}
            </h1>
            <p className="mt-1 text-sm text-muted">{t.quantization.subtitle}</p>
          </div>
        </header>

        <SectionTabs
          idPrefix="quant"
          ariaLabel={t.quantization.tabsAriaLabel}
          tabs={tabs}
          activeTab={activeTab}
          onSelectTab={selectTab}
        >
          <div className="pt-6">
            {activeTab === 'quantization' ? <QuantizationWorkspace /> : <LayersPage embedded />}
          </div>
        </SectionTabs>
      </div>
    </section>
  );
}
