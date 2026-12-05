import { AlertCircle, RefreshCw } from 'lucide-react';
import { type KeyboardEvent, useCallback, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { GlassPanel } from '@/components/ui/GlassPanel';
import { LayersPage } from '@/features/layers/components/LayersPage';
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

  return (
    <div className="space-y-6">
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

      {setup.loadStatus === 'ready' && !hasFolders ? (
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
        {hasFolders ? (
          <div className="lg:col-span-5">
            <QuantizationRecipeForm
              folderDownloads={setup.folderDownloads}
              machines={setup.machines}
              machinesAvailable={setup.machinesAvailable}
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

        <div className={`space-y-6 ${hasFolders ? 'lg:col-span-7' : 'lg:col-span-12'}`}>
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
  const quantizationTabRef = useRef<HTMLButtonElement | null>(null);
  const layersTabRef = useRef<HTMLButtonElement | null>(null);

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

  const handleTabKeyDown = (current: QuantizationTab, event: KeyboardEvent<HTMLButtonElement>) => {
    let nextTab: QuantizationTab | null = null;
    if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') {
      nextTab = current === 'quantization' ? 'layers' : 'quantization';
    } else if (event.key === 'Home') {
      nextTab = 'quantization';
    } else if (event.key === 'End') {
      nextTab = 'layers';
    }
    if (!nextTab) {
      return;
    }
    event.preventDefault();
    selectTab(nextTab);
    if (nextTab === 'quantization') {
      quantizationTabRef.current?.focus();
    } else {
      layersTabRef.current?.focus();
    }
  };

  return (
    <section className="relative min-h-[calc(100vh-4rem)] overflow-hidden">
      <div className="quant-glass-blobs" aria-hidden="true">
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

          <div
            role="tablist"
            aria-label={t.quantization.tabsAriaLabel}
            className="inline-flex items-center rounded-full border border-border bg-surface/80 p-1 backdrop-blur-sm"
          >
            <button
              ref={quantizationTabRef}
              id="quant-tab-quantization"
              type="button"
              role="tab"
              aria-selected={activeTab === 'quantization'}
              aria-controls="quant-panel-quantization"
              tabIndex={activeTab === 'quantization' ? 0 : -1}
              onClick={() => selectTab('quantization')}
              onKeyDown={(event) => handleTabKeyDown('quantization', event)}
              className={`rounded-full px-4 py-1.5 text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                activeTab === 'quantization'
                  ? 'bg-raised text-ink'
                  : 'text-muted hover:text-ink'
              }`}
            >
              {t.quantization.tabQuantization}
            </button>
            <button
              ref={layersTabRef}
              id="quant-tab-layers"
              type="button"
              role="tab"
              aria-selected={activeTab === 'layers'}
              aria-controls="quant-panel-layers"
              tabIndex={activeTab === 'layers' ? 0 : -1}
              onClick={() => selectTab('layers')}
              onKeyDown={(event) => handleTabKeyDown('layers', event)}
              className={`rounded-full px-4 py-1.5 text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                activeTab === 'layers' ? 'bg-raised text-ink' : 'text-muted hover:text-ink'
              }`}
            >
              {t.quantization.tabLayers}
            </button>
          </div>
        </header>

        <div
          id="quant-panel-quantization"
          role="tabpanel"
          aria-labelledby="quant-tab-quantization"
          hidden={activeTab !== 'quantization'}
        >
          {activeTab === 'quantization' ? <QuantizationWorkspace /> : null}
        </div>

        <div
          id="quant-panel-layers"
          role="tabpanel"
          aria-labelledby="quant-tab-layers"
          hidden={activeTab !== 'layers'}
        >
          {activeTab === 'layers' ? <LayersPage embedded /> : null}
        </div>
      </div>
    </section>
  );
}
