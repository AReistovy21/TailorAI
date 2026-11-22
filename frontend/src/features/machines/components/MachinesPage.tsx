import { AlertCircle, Plus, RefreshCw } from 'lucide-react';
import { useCallback, useState } from 'react';
import { Badge } from '@/components/ui/badge';
import { useCompatibilityCheck } from '../hooks/useCompatibilityCheck';
import { useDownloadedModels } from '../hooks/useDownloadedModels';
import { useInstalledEngines } from '../hooks/useInstalledEngines';
import { useMachines } from '../hooks/useMachines';
import { useRegisteredEngines } from '../hooks/useRegisteredEngines';
import { DownloadedModelsSection } from './DownloadedModelsSection';
import { ImportEngineDialog } from './ImportEngineDialog';
import { MachinesHardwareSection } from './MachinesHardwareSection';
import { RegisteredEnginesSection } from './RegisteredEnginesSection';

export function MachinesPage() {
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

  const [isImportOpen, setIsImportOpen] = useState(false);
  const handleCloseImport = useCallback(() => setIsImportOpen(false), []);

  const handleRefreshAll = useCallback(() => {
    void Promise.all([
      refreshMachines(),
      refreshDownloads(),
      refreshRegisteredEngines(),
      refreshInstalled(),
    ]);
  }, [refreshMachines, refreshDownloads, refreshRegisteredEngines, refreshInstalled]);

  return (
    <section className="space-y-8">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-balance text-2xl font-semibold tracking-tight text-[#F8FAFC]">
            Macchine
          </h1>
          <p className="mt-1 text-sm text-[#94A3B8]">
            Dispositivi disponibili, inventario hardware e motori di inferenza.
          </p>
        </div>
        <button
          type="button"
          onClick={handleRefreshAll}
          className="inline-flex items-center gap-1.5 rounded-lg border border-borderSubtle bg-elevated px-3 py-2 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Aggiorna</span>
        </button>
      </header>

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

      <section aria-labelledby="engines-heading" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2
              id="engines-heading"
              className="text-balance text-lg font-semibold tracking-tight text-[#F8FAFC]"
            >
              Motori installati
            </h2>
            <p className="mt-0.5 text-sm text-[#94A3B8]">
              Motori locali pronti per l&apos;esecuzione dei modelli.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setIsImportOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-3.5 py-2 text-xs font-medium text-white transition-colors hover:bg-primaryBright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Import engine</span>
          </button>
        </div>

        {installedStatus === 'loading' ? (
          <div className="rounded-2xl border border-borderSubtle bg-surface p-6 text-sm text-[#94A3B8]">
            Caricamento motori…
          </div>
        ) : null}

        {installedStatus === 'error' ? (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-statusDanger/40 bg-statusDanger/10 p-6 text-sm text-statusDanger"
          >
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{installedError ?? 'Errore durante il caricamento dei motori.'}</span>
            </div>
            <button
              type="button"
              onClick={() => void refreshInstalled()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-borderSubtle bg-elevated px-3 py-1.5 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Riprova</span>
            </button>
          </div>
        ) : null}

        {installedStatus === 'ready' && installedEngines.length === 0 ? (
          <div className="rounded-2xl border border-borderSubtle bg-surface p-6 text-sm text-[#94A3B8]">
            Nessun motore installato.
          </div>
        ) : null}

        {installedStatus === 'ready' && installedEngines.length > 0 ? (
          <ul className="grid gap-3 sm:grid-cols-2">
            {installedEngines.map((engine) => (
              <li
                key={engine.id}
                className="rounded-2xl border border-borderSubtle bg-surface p-4"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p translate="no" className="truncate text-sm font-semibold text-[#F8FAFC]">
                      {engine.name}
                    </p>
                    <p translate="no" className="mt-0.5 text-xs text-[#64748B]">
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
      </section>

      <ImportEngineDialog
        open={isImportOpen}
        onClose={handleCloseImport}
        onImported={refreshInstalled}
      />
    </section>
  );
}
