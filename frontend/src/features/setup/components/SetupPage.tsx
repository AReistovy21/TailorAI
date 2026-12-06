import { GlassBackdrop } from '@/components/ui/GlassBackdrop';
import { useLanguage } from '@/lib/i18n';
import { formatCount } from '../format';
import { useCatalogBrowser } from '../hooks/useCatalogBrowser';
import { CatalogControls } from './CatalogControls';
import { ModelListSection } from './ModelListSection';

export function SetupPage() {
  const catalog = useCatalogBrowser();
  const { language, t } = useLanguage();

  return (
    <section className="relative min-h-[calc(100vh-4rem)] overflow-hidden">
      <GlassBackdrop />
      <div className="relative z-10 space-y-6">
      <header className="space-y-1">
        <h1 className="text-balance text-2xl font-semibold tracking-tight text-ink">
          {t.setup.heading}
        </h1>
        <p className="text-[13px] text-muted">
          {catalog.catalogTotal > 0
            ? `${formatCount(catalog.catalogTotal, language)} ${t.setup.modelsCountSuffix}`
            : t.setup.subtitleDefault}
        </p>
      </header>

      <CatalogControls
        families={catalog.families}
        familiesStatus={catalog.familiesStatus}
        familiesError={catalog.familiesError}
        selectedFamily={catalog.selectedFamily}
        onSelectFamily={catalog.selectFamily}
        onRetryFamilies={catalog.reloadFamilies}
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

      {catalog.selectedFamily ? (
        <ModelListSection
          mode={catalog.mode}
          status={catalog.modelsStatus}
          errorMessage={catalog.modelsError}
          runnableModels={catalog.runnableModels}
          catalogModels={catalog.catalogModels}
          offset={catalog.offset}
          catalogTotal={catalog.catalogTotal}
          onPageChange={catalog.setOffset}
          onRetry={catalog.reloadModels}
        />
      ) : null}
    </div>
    </section>
  );
}
