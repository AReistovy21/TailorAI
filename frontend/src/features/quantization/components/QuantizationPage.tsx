import { AlertCircle, FolderDown, RefreshCw } from 'lucide-react';
import { useCallback } from 'react';
import { Link } from 'react-router-dom';
import { useT } from '@/lib/i18n';
import { useArtifacts } from '../hooks/useArtifacts';
import { useQuantizationJob } from '../hooks/useQuantizationJob';
import { useQuantizationSetup } from '../hooks/useQuantizationSetup';
import { ArtifactsListPanel } from './ArtifactsListPanel';
import { QuantizationJobPanel } from './QuantizationJobPanel';
import { QuantizationRecipeForm } from './QuantizationRecipeForm';

export function QuantizationPage() {
  const t = useT();
  const setup = useQuantizationSetup();
  const artifactsState = useArtifacts();

  const handleJobSucceeded = useCallback(async () => {
    await artifactsState.resetAndRefresh();
  }, [artifactsState]);

  const job = useQuantizationJob(handleJobSucceeded);

  const handleRefreshAll = useCallback(() => {
    void Promise.all([setup.reloadSetup(), artifactsState.refresh()]);
  }, [setup, artifactsState]);

  const isJobRunning =
    job.activeJobId !== null &&
    !job.stream.isComplete &&
    !job.stream.isError &&
    job.stream.status !== 'failed' &&
    job.stream.status !== 'cancelled' &&
    job.stream.status !== 'succeeded';

  const hasFolders = setup.loadStatus === 'ready' && setup.folderDownloads.length > 0;

  return (
    <section className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-balance text-2xl font-semibold tracking-tight text-ink">
            {t.quantization.heading}
          </h1>
          <p className="mt-1 text-sm text-muted">{t.quantization.subtitle}</p>
        </div>
        <button
          type="button"
          disabled={setup.loadStatus === 'loading'}
          onClick={handleRefreshAll}
          className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 py-2 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{t.common.refresh}</span>
        </button>
      </header>

      {setup.loadStatus === 'loading' ? (
        <div className="rounded-panel border border-border bg-surface p-6 text-sm text-muted">
          {t.quantization.loadingSetup}
        </div>
      ) : null}

      {setup.loadStatus === 'error' ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-panel border border-bannerErrorBorder bg-bannerErrorBg p-6 text-sm text-bannerErrorTitle"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <span>{setup.loadError ?? t.quantization.loadSetupError}</span>
          </div>
          <button
            type="button"
            onClick={() => void setup.reloadSetup()}
            className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.common.retry}</span>
          </button>
        </div>
      ) : null}

      {setup.loadStatus === 'ready' && !hasFolders ? (
        <div className="rounded-panel border border-border bg-surface p-6">
          <div className="flex items-start gap-3">
            <FolderDown className="mt-0.5 h-5 w-5 shrink-0 text-accent" aria-hidden="true" />
            <div className="space-y-2">
              <h2 className="text-base font-semibold text-ink">
                {t.quantization.emptyFoldersTitle}
              </h2>
              <p className="text-sm text-muted">{t.quantization.emptyFoldersDescription}</p>
              <Link
                to="/setup"
                className="inline-flex items-center rounded-control bg-accent px-3.5 py-2 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                {t.quantization.goToModels}
              </Link>
            </div>
          </div>
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-12">
        {hasFolders ? (
          <div className="lg:col-span-5">
            <QuantizationRecipeForm
              folderDownloads={setup.folderDownloads}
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
          <QuantizationJobPanel jobId={job.activeJobId} stream={job.stream} />
          <ArtifactsListPanel
            artifacts={artifactsState.artifacts}
            total={artifactsState.total}
            offset={artifactsState.offset}
            pageSize={artifactsState.pageSize}
            status={artifactsState.status}
            error={artifactsState.error}
            onPageChange={artifactsState.setOffset}
            onRetry={artifactsState.refresh}
          />
        </div>
      </div>
    </section>
  );
}
