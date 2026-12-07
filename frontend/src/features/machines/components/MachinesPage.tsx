import { CollapsibleSection } from './CollapsibleSection';
import { AlertCircle, Plus, RefreshCw } from 'lucide-react';
import { useCallback, useState } from 'react';
import { Badge } from '@/components/ui/badge';
import { CloudProvidersSection } from '@/features/providers/components/CloudProvidersSection';
import { useT } from '@/lib/i18n';
import { useColabOAuth } from '../hooks/useColabOAuth';
import { useCompatibilityCheck } from '../hooks/useCompatibilityCheck';
import { useDownloadedModels } from '../hooks/useDownloadedModels';
import { useInstalledEngines } from '../hooks/useInstalledEngines';
import { useMachines } from '../hooks/useMachines';
import { useRegisteredEngines } from '../hooks/useRegisteredEngines';
import { ColabConnectCard } from './ColabConnectCard';
import { DownloadedModelsSection } from './DownloadedModelsSection';
import { ImportEngineDialog } from './ImportEngineDialog';
import { MachinesHardwareSection } from './MachinesHardwareSection';
import { RegisteredEnginesSection } from './RegisteredEnginesSection';

export function MachinesPage() {
  const t = useT();
  const {
    machines,
    status: machinesStatus,
    errorMessage: machinesError,
    refresh: refreshMachines,
  } = useMachines();
  const {
    downloads,
    total: downloadsTotal,
    offset: downloadsOffset,
    pageSize: downloadsPageSize,
    setOffset: setDownloadsOffset,
    status: downloadsStatus,
    errorMessage: downloadsError,
    refresh: refreshDownloads,
  } = useDownloadedModels();
  const {
    engines: registeredEngines,
    status: registeredStatus,
    errorMessage: registeredError,
    refresh: refreshRegisteredEngines,
  } = useRegisteredEngines();
  const {
    resultsByEngine,
    isChecking: isCheckingCompatibility,
    globalError: compatibilityGlobalError,
    lastQuery: lastCompatibilityQuery,
    checkEngines,
  } = useCompatibilityCheck();
  const {
    engines: installedEngines,
    status: installedStatus,
    errorMessage: installedError,
    refresh: refreshInstalled,
  } = useInstalledEngines();
  const colabOAuth = useColabOAuth();
  const { refresh: refreshColab } = colabOAuth;

  const [isImportOpen, setIsImportOpen] = useState(false);
  const handleCloseImport = useCallback(() => setIsImportOpen(false), []);

  const handleRefreshAll = useCallback(() => {
    void Promise.all([
      refreshMachines(),
      refreshDownloads(),
      refreshRegisteredEngines(),
      refreshInstalled(),
      refreshColab(),
    ]);
  }, [
    refreshMachines,
    refreshDownloads,
    refreshRegisteredEngines,
    refreshInstalled,
    refreshColab,
  ]);

  return (
    <section className="space-y-8">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-balance text-2xl font-semibold tracking-tight text-ink">
            {t.machines.heading}
          </h1>
          <p className="mt-1 text-sm text-muted">{t.machines.subtitle}</p>
        </div>
        <button
          type="button"
          onClick={handleRefreshAll}
          className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 py-2 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{t.common.refresh}</span>
        </button>
      </header>

      <CloudProvidersSection />

      <ColabConnectCard
        status={colabOAuth.status}
        errorMessage={colabOAuth.errorMessage}
        isStarting={colabOAuth.isStarting}
        isDisconnecting={colabOAuth.isDisconnecting}
        toast={colabOAuth.toast}
        onDismissToast={colabOAuth.dismissToast}
        onNotConnected={colabOAuth.markNotConnected}
        onRefresh={colabOAuth.refresh}
        onConnect={colabOAuth.connect}
        onDisconnect={colabOAuth.disconnect}
      />

      <MachinesHardwareSection
        machines={machines}
        status={machinesStatus}
        errorMessage={machinesError}
        onRetry={refreshMachines}
      />

      <DownloadedModelsSection
        downloads={downloads}
        total={downloadsTotal}
        offset={downloadsOffset}
        pageSize={downloadsPageSize}
        onPageChange={setDownloadsOffset}
        status={downloadsStatus}
        errorMessage={downloadsError}
        onRetry={refreshDownloads}
      />

      <RegisteredEnginesSection
        engines={registeredEngines}
        status={registeredStatus}
        errorMessage={registeredError}
        onRetry={refreshRegisteredEngines}
        compatibilityResults={resultsByEngine}
        isCheckingCompatibility={isCheckingCompatibility}
        compatibilityGlobalError={compatibilityGlobalError}
        lastCompatibilityQuery={lastCompatibilityQuery}
        onCheckCompatibility={checkEngines}
      />

      <CollapsibleSection
        headingId="engines-heading"
        heading={t.machines.installedEnginesHeading}
        subtitle={t.machines.installedEnginesSubtitle}
        actions={
          <button
            type="button"
            onClick={() => setIsImportOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-control bg-accent px-3.5 py-2 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.machines.importEngineButton}</span>
          </button>
        }
      >

        {installedStatus === 'loading' ? (
          <div className="rounded-panel border border-border bg-surface p-6 text-sm text-muted">
            {t.machines.installedEnginesLoading}
          </div>
        ) : null}

        {installedStatus === 'error' ? (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-3 rounded-panel border border-bannerErrorBorder bg-bannerErrorBg p-6 text-sm text-bannerErrorTitle"
          >
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
              <span>{installedError ?? t.machines.installedEnginesLoadError}</span>
            </div>
            <button
              type="button"
              onClick={() => void refreshInstalled()}
              className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t.common.retry}</span>
            </button>
          </div>
        ) : null}

        {installedStatus === 'ready' && installedEngines.length === 0 ? (
          <div className="rounded-panel border border-border bg-surface p-6 text-sm text-muted">
            {t.machines.installedEnginesEmpty}
          </div>
        ) : null}

        {installedStatus === 'ready' && installedEngines.length > 0 ? (
          <ul className="grid gap-3 sm:grid-cols-2">
            {installedEngines.map((engine) => (
              <li
                key={engine.id}
                className="rounded-panel border border-border bg-surface p-4"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p translate="no" className="truncate text-sm font-semibold text-ink">
                      {engine.name}
                    </p>
                    <p translate="no" className="mt-0.5 text-xs text-faint">
                      {engine.provider} · {engine.apiStyle} · {engine.version}
                    </p>
                  </div>
                </div>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {engine.supportedFormats.map((format) => (
                    <Badge key={format} translate="no" variant="neutral">
                      {format}
                    </Badge>
                  ))}
                </div>
              </li>
            ))}
          </ul>
        ) : null}
      </CollapsibleSection>

      <ImportEngineDialog
        open={isImportOpen}
        onClose={handleCloseImport}
        onImported={refreshInstalled}
      />
    </section>
  );
}
