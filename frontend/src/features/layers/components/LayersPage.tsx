import { useMemo } from 'react';
import { useLanguage } from '@/lib/i18n';
import { useCalibrationSets } from '../hooks/useCalibrationSets';
import { useLayerAnalysis } from '../hooks/useLayerAnalysis';
import { useMixedPrecision } from '../hooks/useMixedPrecision';
import { getLayersCopy } from '../i18n';
import { CalibrationSetsPanel } from './CalibrationSetsPanel';
import { LayerAnalysisPanel } from './LayerAnalysisPanel';
import { MixedPrecisionPanel } from './MixedPrecisionPanel';

export interface LayersPageProps {
  embedded?: boolean;
}

export function LayersPage({ embedded = false }: LayersPageProps = {}) {
  const { language } = useLanguage();
  const copy = useMemo(() => getLayersCopy(language), [language]);

  const calibration = useCalibrationSets();
  const analysis = useLayerAnalysis();
  const mixed = useMixedPrecision();

  const panels = (
    <>
      <CalibrationSetsPanel
        sets={calibration.sets}
        total={calibration.total}
        offset={calibration.offset}
        pageSize={calibration.pageSize}
        status={calibration.status}
        isRefreshing={calibration.isRefreshing}
        loadError={calibration.loadError}
        isCreating={calibration.isCreating}
        createError={calibration.createError}
        validationErrors={calibration.validationErrors}
        onPageChange={calibration.setOffset}
        onRefresh={calibration.refresh}
        onCreate={calibration.createSet}
      />

      <LayerAnalysisPanel
        setupStatus={analysis.setupStatus}
        setupError={analysis.setupError}
        artifacts={analysis.artifacts}
        calibrationSets={calibration.sets}
        analyses={analysis.analyses}
        selectedAnalysisId={analysis.selectedAnalysisId}
        onSelectAnalysis={analysis.setSelectedAnalysisId}
        selectedAnalysis={analysis.selectedAnalysis}
        isLoadingDetail={analysis.isLoadingDetail}
        detailError={analysis.detailError}
        isSubmitting={analysis.isSubmitting}
        submitError={analysis.submitError}
        validationErrors={analysis.validationErrors}
        activeJobId={analysis.activeJobId}
        isCancelling={analysis.isCancelling}
        stream={analysis.stream}
        lowPlanLayers={mixed.lowPlanLayers}
        onReload={analysis.reloadAll}
        onSubmitAnalysis={analysis.submitAnalysis}
        onCancelJob={analysis.cancelActiveJob}
      />

      <MixedPrecisionPanel
        analyses={analysis.analyses}
        selectedAnalysisId={analysis.selectedAnalysisId}
        artifacts={analysis.artifacts}
        calibrationSets={calibration.sets}
        isPreviewing={mixed.isPreviewing}
        previewError={mixed.previewError}
        previewValidationErrors={mixed.previewValidationErrors}
        plan={mixed.plan}
        editableRules={mixed.editableRules}
        activeTensorOverrides={mixed.activeTensorOverrides}
        onPreviewPlan={mixed.previewPlan}
        onToggleRule={mixed.toggleRule}
        onChangeRuleBits={mixed.setRuleBits}
        quantizeSetupStatus={mixed.quantizeSetupStatus}
        folderDownloads={mixed.folderDownloads}
        engines={mixed.engines}
        machines={mixed.machines}
        selectedEngine={mixed.selectedEngine}
        onSelectEngine={mixed.setSelectedEngine}
        selectedMachineId={mixed.selectedMachineId}
        onSelectMachineId={mixed.setSelectedMachineId}
        ggufOptions={mixed.ggufOptions}
        isLoadingOptions={mixed.isLoadingOptions}
        isStartingQuantization={mixed.isStartingQuantization}
        quantizeError={mixed.quantizeError}
        quantizeValidationErrors={mixed.quantizeValidationErrors}
        quantizeJobId={mixed.quantizeJobId}
        isCancellingQuantize={mixed.isCancellingQuantize}
        quantizeStream={mixed.quantizeStream}
        onSubmitQuantization={mixed.submitQuantization}
        onCancelQuantizeJob={mixed.cancelQuantizeJob}
      />
    </>
  );

  if (embedded) {
    return (
      <div className="space-y-6">
        <p className="text-sm text-muted">{copy.subtitle}</p>
        {panels}
      </div>
    );
  }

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
            {copy.heading}
          </h1>
          <p className="mt-1 text-sm text-muted">{copy.subtitle}</p>
        </header>

        {panels}
      </div>
    </section>
  );
}
