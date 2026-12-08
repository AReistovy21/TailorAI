import { AlertCircle, RefreshCw } from 'lucide-react';
import { useCallback, useState } from 'react';
import { Link } from 'react-router-dom';
import { ColabErrorToast } from '@/components/ui/ColabErrorToast';
import { GlassPanel } from '@/components/ui/GlassPanel';
import { useColabErrorNotification } from '@/features/machines/hooks/useColabErrorNotification';
import { useTrainingDatasets } from '../hooks/useTrainingDatasets';
import { useTrainingJob } from '../hooks/useTrainingJob';
import { useTrainingRuns } from '../hooks/useTrainingRuns';
import { useTrainingSetup } from '../hooks/useTrainingSetup';
import { useTrainingT } from '../i18n';
import { DatasetsPanel } from './DatasetsPanel';
import { TrainingGateBanner } from './TrainingGateBanner';
import { TrainingJobDetailPanel } from './TrainingJobDetailPanel';
import { TrainingRunForm } from './TrainingRunForm';
import { TrainingRunsPanel } from './TrainingRunsPanel';

export function TrainingPage() {
  const { t, tt } = useTrainingT();
  const setup = useTrainingSetup();
  const datasetsState = useTrainingDatasets();
  const runsState = useTrainingRuns();
  const [preferredDatasetId, setPreferredDatasetId] = useState<string | null>(null);

  const { resetAndRefresh: resetRunsAndRefresh } = runsState;
  const { refreshArtifacts } = setup;
  const { importDataset } = datasetsState;

  const handleJobFinished = useCallback(async () => {
    await Promise.all([resetRunsAndRefresh(), refreshArtifacts()]);
  }, [resetRunsAndRefresh, refreshArtifacts]);

  const job = useTrainingJob(handleJobFinished);
  const activeRun = runsState.runs.find((run) => run.jobId === job.activeJobId) ?? null;
  const colabToast = useColabErrorNotification({
    submitErrorCode: job.submitError?.code,
    submitAttempt: job.submitAttempt,
    streamErrorCode: job.stream.error?.code,
    runErrorCode: activeRun?.errorCode,
    jobId: job.activeJobId,
    runId: activeRun?.id,
  });

  const handleImportDataset = useCallback(
    async (input: { file: File; name?: string }) => {
      const created = await importDataset(input);
      if (created) {
        setPreferredDatasetId(created.id);
      }
      return created;
    },
    [importDataset],
  );

  const isJobRunning =
    job.activeJobId !== null &&
    !job.cancelledLocally &&
    !job.stream.isComplete &&
    !job.stream.isError &&
    job.stream.status !== 'succeeded' &&
    job.stream.status !== 'failed' &&
    job.stream.status !== 'cancelled';

  const hasFolders = setup.loadStatus === 'ready' && setup.folderDownloads.length > 0;
  const showRunForm = hasFolders || setup.colabConnected;

  return (
    <section className="relative min-h-[calc(100vh-4rem)] overflow-hidden">
      <div className="quant-glass-blobs quant-glass-blobs--page" aria-hidden="true">
        <div className="quant-glass-blob -left-16 top-10 h-80 w-80 bg-glowSky opacity-30" />
        <div className="quant-glass-blob left-[30%] top-[38%] h-96 w-96 bg-glowEmerald opacity-25" />
        <div className="quant-glass-blob -right-12 top-16 h-80 w-80 bg-glowRose opacity-25" />
        <div className="quant-glass-blob bottom-10 right-[18%] h-80 w-80 bg-glowIndigo opacity-35" />
      </div>

      <div className="relative z-10 space-y-6">
        <header>
          <h1 className="text-balance text-2xl font-semibold tracking-tight text-ink">
            {tt.page.heading}
          </h1>
          <p className="mt-1 text-sm text-muted">{tt.page.subtitle}</p>
        </header>

        <ColabErrorToast
          message={colabToast.notification?.message ?? null}
          code={colabToast.notification?.code ?? null}
          onDismiss={colabToast.dismiss}
          dismissAriaLabel={t.machines.colab.dismissToastAria}
        />

        {setup.loadStatus === 'loading' ? (
          <GlassPanel className="text-sm text-muted">{tt.page.loadingSetup}</GlassPanel>
        ) : null}

        {setup.loadStatus === 'error' ? (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-3 rounded-[28px] border border-bannerErrorBorder bg-bannerErrorBg p-6 text-sm text-bannerErrorTitle"
          >
            <div className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
              <div className="space-y-0.5">
                <p className="font-medium text-ink">
                  {setup.loadError?.message ?? tt.page.loadSetupError}
                </p>
                {setup.loadError?.code ? (
                  <code translate="no" className="font-mono text-xs text-bannerErrorTitle">
                    {setup.loadError.code}
                  </code>
                ) : null}
              </div>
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

        {setup.loadStatus === 'ready' ? (
          <TrainingGateBanner
            machines={setup.machines}
            machinesAvailable={setup.machinesAvailable}
            colabConnected={setup.colabConnected}
            selectedMachineId={setup.selectedMachineId}
            onMachineChange={setup.setSelectedMachineId}
            gateStatus={setup.gateStatus}
            gateError={setup.gateError}
            qloraGate={setup.qloraGate}
            lora16Gate={setup.lora16Gate}
            onRetry={setup.reloadGate}
          />
        ) : null}

        <DatasetsPanel
          datasets={datasetsState.datasets}
          total={datasetsState.total}
          offset={datasetsState.offset}
          pageSize={datasetsState.pageSize}
          status={datasetsState.status}
          isRefreshing={datasetsState.isRefreshing}
          error={datasetsState.error}
          isImporting={datasetsState.isImporting}
          importError={datasetsState.importError}
          onClearImportError={datasetsState.clearImportError}
          onImportDataset={handleImportDataset}
          onPageChange={datasetsState.setOffset}
          onRetry={datasetsState.refresh}
        />

        {setup.loadStatus === 'ready' && !showRunForm ? (
          <GlassPanel className="space-y-3">
            <div className="space-y-1">
              <h2 className="text-[17px] font-semibold tracking-tight text-ink">
                {tt.page.emptyModelsTitle}
              </h2>
              <p className="text-xs text-muted">{tt.page.emptyModelsDescription}</p>
            </div>
            <Link
              to="/setup"
              className="inline-flex items-center rounded-full bg-accent px-4 py-2 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {tt.page.goToModels}
            </Link>
          </GlassPanel>
        ) : null}

        <div className="grid gap-6 lg:grid-cols-12">
          {showRunForm ? (
            <div className="lg:col-span-5">
              <TrainingRunForm
                folderDownloads={setup.folderDownloads}
                datasets={datasetsState.datasets}
                preferredDatasetId={preferredDatasetId}
                machines={setup.machines}
                machinesAvailable={setup.machinesAvailable}
                colabConnected={setup.colabConnected}
                onColabNotConnected={setup.markColabNotConnected}
                targets={setup.targets}
                selectedMachineId={setup.selectedMachineId}
                onMachineChange={setup.setSelectedMachineId}
                qloraGate={setup.qloraGate}
                lora16Gate={setup.lora16Gate}
                isSubmitting={job.isSubmitting}
                isJobRunning={isJobRunning}
                submitError={job.submitError}
                validationErrors={job.validationErrors}
                onSubmitRun={job.submitRun}
              />
            </div>
          ) : null}

          <div className={`space-y-6 ${showRunForm ? 'lg:col-span-7' : 'lg:col-span-12'}`}>
            <TrainingJobDetailPanel
              jobId={job.activeJobId}
              jobMeta={job.activeJobMeta}
              activeRun={activeRun}
              stream={job.stream}
              isCancelling={job.isCancelling}
              cancelledLocally={job.cancelledLocally}
              cancelError={job.cancelError}
              onCancelJob={job.cancelActiveJob}
              selectedRun={runsState.selectedRun}
              detailStatus={runsState.detailStatus}
              detailError={runsState.detailError}
              artifactsById={setup.artifactsById}
              onCloseDetail={runsState.clearSelectedRun}
            />

            <TrainingRunsPanel
              runs={runsState.runs}
              total={runsState.total}
              offset={runsState.offset}
              pageSize={runsState.pageSize}
              status={runsState.status}
              isRefreshing={runsState.isRefreshing}
              error={runsState.error}
              machines={setup.machines}
              selectedRunId={runsState.selectedRun?.id ?? null}
              onPageChange={runsState.setOffset}
              onRetry={runsState.refresh}
              onInspectRun={runsState.inspectRun}
            />
          </div>
        </div>
      </div>
    </section>
  );
}
