import { MessageSquare } from 'lucide-react';
import { useCallback } from 'react';
import { Link } from 'react-router-dom';
import { useCatalogBrowser } from '../hooks/useCatalogBrowser';
import { useModelDownload } from '../hooks/useModelDownload';
import { useModelInspector, type SelectModelOptions } from '../hooks/useModelInspector';
import { CatalogControls } from './CatalogControls';
import { FamilyPicker } from './FamilyPicker';
import { ModelInspectorPanel } from './ModelInspectorPanel';
import { ModelListSection } from './ModelListSection';

export function SetupPage() {
  const catalog = useCatalogBrowser();
  const inspector = useModelInspector();
  const download = useModelDownload();

  const handleSelectModel = useCallback(
    async (options: SelectModelOptions) => {
      download.resetDownload();
      await inspector.inspectModel(options);
    },
    [download, inspector],
  );

  const handleCloseInspector = useCallback(() => {
    download.resetDownload();
    inspector.clearSelection();
  }, [download, inspector]);

  return (
    <section className="space-y-8">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-balance text-2xl font-semibold tracking-tight text-[#F8FAFC]">
            Setup
          </h1>
          <p className="mt-1 text-sm text-[#94A3B8]">
            Scegli una famiglia di modelli, controlla le stime per questa macchina e scarica i pesi verificati.
          </p>
        </div>
        <Link
          to="/first-answer"
          className="inline-flex items-center gap-1.5 rounded-lg border border-borderSubtle bg-elevated px-3.5 py-2 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
        >
          <MessageSquare className="h-3.5 w-3.5 text-primaryBright" aria-hidden="true" />
          <span>Vai a Prima risposta</span>
        </Link>
      </header>

      <FamilyPicker
        families={catalog.families}
        status={catalog.familiesStatus}
        errorMessage={catalog.familiesError}
        selectedFamily={catalog.selectedFamily}
        onSelectFamily={catalog.selectFamily}
        onRetry={catalog.reloadFamilies}
      />

      {catalog.selectedFamily ? (
        <CatalogControls
          mode={catalog.mode}
          onModeChange={catalog.setMode}
          context={catalog.context}
          kvBits={catalog.kvBits}
          onApplyRunnableParams={catalog.applyRunnableParams}
          scanSummary={catalog.scanSummary}
          searchQuery={catalog.searchQuery}
          gatedFilter={catalog.gatedFilter}
          onApplyCatalogFilters={catalog.applyCatalogFilters}
        />
      ) : null}

      <ModelInspectorPanel
        selectedModelId={inspector.selectedModelId}
        selectedModelGated={inspector.selectedModelGated}
        requirementsStatus={inspector.requirementsStatus}
        requirementsError={inspector.requirementsError}
        requirements={inspector.requirements}
        selectedWeightFile={inspector.selectedWeightFile}
        onWeightFileChange={inspector.setSelectedWeightFile}
        context={inspector.context}
        onContextChange={inspector.setContext}
        kvBits={inspector.kvBits}
        onKvBitsChange={inspector.setKvBits}
        fitStatus={inspector.fitStatus}
        fitError={inspector.fitError}
        fitEstimate={inspector.fitEstimate}
        onRecalculateFit={inspector.recalculateFit}
        onClose={handleCloseInspector}
        downloadPhase={download.phase}
        downloadStatus={download.status}
        downloadProgress={download.progress}
        downloadMessage={download.message}
        downloadLogs={download.logs}
        downloadError={download.errorMessage}
        downloadResult={download.downloadResult}
        isCancelling={download.isCancelling}
        onStartDownload={download.startDownload}
        onCancelDownload={download.cancelDownload}
      />

      {catalog.selectedFamily ? (
        <ModelListSection
          mode={catalog.mode}
          status={catalog.modelsStatus}
          errorMessage={catalog.modelsError}
          runnableModels={catalog.runnableModels}
          catalogModels={catalog.catalogModels}
          selectedModelId={inspector.selectedModelId}
          context={catalog.context}
          kvBits={catalog.kvBits}
          offset={catalog.offset}
          catalogTotal={catalog.catalogTotal}
          onPageChange={catalog.setOffset}
          onSelectModel={handleSelectModel}
          onRetry={catalog.reloadModels}
        />
      ) : null}
    </section>
  );
}
