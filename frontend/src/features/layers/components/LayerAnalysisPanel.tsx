import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, Play, RefreshCw } from 'lucide-react';
import { useEffect, useMemo } from 'react';
import { useForm } from 'react-hook-form';
import { Link } from 'react-router-dom';
import { Badge } from '@/components/ui/badge';
import { GLASS_INSET_CLASS, GlassPanel } from '@/components/ui/GlassPanel';
import { JobProgressCard } from '@/features/jobs/components/JobProgressCard';
import type { UseJobStreamResult } from '@/features/jobs/hooks/useJobStream';
import { formatArtifactDisplayName } from '@/features/quantization/format';
import type { Artifact } from '@/features/quantization/schemas';
import type { ValidationErrorItem } from '@/lib/http';
import { getLocale, useLanguage } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import type { LayersDomainError } from '../api';
import { getLayersCopy } from '../i18n';
import {
  type CalibrationSet,
  createLayerAnalysisFormSchema,
  type LayerAnalysis,
  type LayerAnalysisCreate,
  type LayerAnalysisFormValues,
} from '../schemas';
import { LayerContributionChart } from './LayerContributionChart';

export interface LayerAnalysisPanelProps {
  setupStatus: 'loading' | 'ready' | 'error';
  setupError: LayersDomainError | null;
  artifacts: Artifact[];
  calibrationSets: CalibrationSet[];
  analyses: LayerAnalysis[];
  selectedAnalysisId: string;
  onSelectAnalysis: (analysisId: string) => void;
  selectedAnalysis: LayerAnalysis | null;
  isLoadingDetail: boolean;
  detailError: LayersDomainError | null;
  isSubmitting: boolean;
  submitError: LayersDomainError | null;
  validationErrors: ValidationErrorItem[];
  activeJobId: string | null;
  isCancelling: boolean;
  stream: UseJobStreamResult;
  lowPlanLayers: Set<number>;
  onReload: () => Promise<void>;
  onSubmitAnalysis: (input: LayerAnalysisCreate) => Promise<void>;
  onCancelJob: () => Promise<void>;
}

const KNOWN_FIELDS = new Set<keyof LayerAnalysisFormValues>([
  'artifactId',
  'calibrationSetId',
  'maxTokens',
]);

function mapServerField(loc: Array<string | number>): keyof LayerAnalysisFormValues | null {
  const leaf = String(loc[loc.length - 1] ?? '');
  return KNOWN_FIELDS.has(leaf as keyof LayerAnalysisFormValues)
    ? (leaf as keyof LayerAnalysisFormValues)
    : null;
}

export function LayerAnalysisPanel({
  setupStatus,
  setupError,
  artifacts,
  calibrationSets,
  analyses,
  selectedAnalysisId,
  onSelectAnalysis,
  selectedAnalysis,
  isLoadingDetail,
  detailError,
  isSubmitting,
  submitError,
  validationErrors,
  activeJobId,
  isCancelling,
  stream,
  lowPlanLayers,
  onReload,
  onSubmitAnalysis,
  onCancelJob,
}: LayerAnalysisPanelProps) {
  const { language } = useLanguage();
  const copy = useMemo(() => getLayersCopy(language), [language]);
  const locale = getLocale(language);
  const schema = useMemo(() => createLayerAnalysisFormSchema(copy), [copy]);

  const defaultArtifactId = artifacts[0]?.id ?? '';
  const defaultCalId = calibrationSets[0]?.id ?? '';

  const {
    register,
    handleSubmit,
    getValues,
    setValue,
    setError,
    formState: { errors },
  } = useForm<LayerAnalysisFormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      artifactId: defaultArtifactId,
      calibrationSetId: defaultCalId,
      maxTokens: '',
    },
  });

  useEffect(() => {
    const ids = new Set(artifacts.map((a) => a.id));
    if (!ids.has(getValues('artifactId')) && defaultArtifactId) {
      setValue('artifactId', defaultArtifactId, { shouldValidate: false });
    }
  }, [artifacts, defaultArtifactId, getValues, setValue]);

  useEffect(() => {
    const ids = new Set(calibrationSets.map((c) => c.id));
    if (!ids.has(getValues('calibrationSetId')) && defaultCalId) {
      setValue('calibrationSetId', defaultCalId, { shouldValidate: false });
    }
  }, [calibrationSets, defaultCalId, getValues, setValue]);

  useEffect(() => {
    for (const item of validationErrors) {
      const field = mapServerField(item.loc);
      if (field) {
        setError(field, { type: 'server', message: item.msg });
      }
    }
  }, [validationErrors, setError]);

  const onValidSubmit = async (values: LayerAnalysisFormValues) => {
    const trimmed = values.maxTokens.trim();
    await onSubmitAnalysis({
      artifactId: values.artifactId,
      calibrationSetId: values.calibrationSetId,
      maxTokens: trimmed.length > 0 ? Number(trimmed) : undefined,
    });
  };

  const isJobRunning =
    activeJobId !== null &&
    !stream.isComplete &&
    !stream.isError &&
    stream.status !== 'failed' &&
    stream.status !== 'cancelled' &&
    stream.status !== 'succeeded';

  const maxContribution = useMemo(() => {
    if (!selectedAnalysis || selectedAnalysis.layers.length === 0) {
      return 1;
    }
    let peak = 0.0001;
    for (const l of selectedAnalysis.layers) {
      if (l.contribution > peak) {
        peak = l.contribution;
      }
    }
    return peak;
  }, [selectedAnalysis]);

  const artifactNameMap = useMemo(() => {
    const map = new Map<string, string>();
    for (const item of artifacts) {
      map.set(
        item.id,
        formatArtifactDisplayName(item.sourceModel, item.format, item.method, item.isFolder),
      );
    }
    return map;
  }, [artifacts]);

  return (
    <GlassPanel aria-labelledby="layers-analysis-heading" className="space-y-5">
      <div>
        <h2
          id="layers-analysis-heading"
          className="text-[17px] font-semibold tracking-tight text-ink"
        >
          {copy.analysis.heading}
        </h2>
        <p className="mt-0.5 text-xs text-muted">{copy.analysis.subtitle}</p>
      </div>

      {setupStatus === 'loading' ? (
        <div role="status" className={cn(GLASS_INSET_CLASS, 'p-4 text-xs text-muted')}>
          {copy.analysis.loadingArtifacts}
        </div>
      ) : null}

      {setupStatus === 'error' && setupError ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg p-4 text-xs text-bannerErrorTitle"
        >
          <div className="flex items-start gap-2">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <div className="space-y-0.5">
              <p className="font-medium text-ink">{setupError.message}</p>
              {setupError.code ? (
                <code translate="no" className="font-mono text-[11px] text-bannerErrorTitle">
                  {setupError.code}
                </code>
              ) : null}
            </div>
          </div>
          <button
            type="button"
            onClick={() => void onReload()}
            className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{copy.retry}</span>
          </button>
        </div>
      ) : null}

      {setupStatus === 'ready' && artifacts.length === 0 ? (
        <div className={cn(GLASS_INSET_CLASS, 'space-y-3 p-4')}>
          <div className="space-y-1">
            <p className="text-sm font-semibold text-ink">{copy.analysis.emptyArtifactsTitle}</p>
            <p className="text-xs text-muted">{copy.analysis.emptyArtifactsDescription}</p>
          </div>
          <Link
            to="/quantization"
            className="inline-flex items-center rounded-full bg-accent px-4 py-1.5 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {copy.analysis.goToQuantization}
          </Link>
        </div>
      ) : null}

      {setupStatus === 'ready' && artifacts.length > 0 ? (
        <form
          onSubmit={(event) => void handleSubmit(onValidSubmit)(event)}
          noValidate
          className={cn(GLASS_INSET_CLASS, 'space-y-4 p-4')}
        >
          <div className="grid gap-3 md:grid-cols-3">
            <div className="min-w-0">
              <label htmlFor="analysis-artifact" className="block text-xs font-medium text-muted">
                {copy.analysis.artifactLabel}
              </label>
              <select
                id="analysis-artifact"
                aria-invalid={errors.artifactId ? 'true' : undefined}
                className="mt-1.5 w-full rounded-[10px] border border-border bg-page px-3 py-2 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
                {...register('artifactId')}
              >
                {artifacts.map((artifact) => (
                  <option key={artifact.id} value={artifact.id}>
                    {formatArtifactDisplayName(
                      artifact.sourceModel,
                      artifact.format,
                      artifact.method,
                      artifact.isFolder,
                    )}{' '}
                    ({artifact.isFolder ? copy.analysis.artifactFolderTag : copy.analysis.artifactFileTag})
                  </option>
                ))}
              </select>
              {errors.artifactId ? (
                <p className="mt-1 text-xs text-danger">{errors.artifactId.message}</p>
              ) : null}
            </div>

            <div className="min-w-0">
              <label htmlFor="analysis-cal-set" className="block text-xs font-medium text-muted">
                {copy.analysis.calibrationSetLabel}
              </label>
              <select
                id="analysis-cal-set"
                aria-invalid={errors.calibrationSetId ? 'true' : undefined}
                className="mt-1.5 w-full rounded-[10px] border border-border bg-page px-3 py-2 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
                {...register('calibrationSetId')}
              >
                {calibrationSets.length === 0 ? (
                  <option value="">{copy.notAvailable}</option>
                ) : (
                  calibrationSets.map((set) => (
                    <option key={set.id} value={set.id}>
                      {set.name} ({copy.calibration.profiles[set.profile]})
                    </option>
                  ))
                )}
              </select>
              {errors.calibrationSetId ? (
                <p className="mt-1 text-xs text-danger">{errors.calibrationSetId.message}</p>
              ) : calibrationSets.length === 0 ? (
                <p className="mt-1 text-[11px] text-muted">{copy.analysis.missingCalibrationHint}</p>
              ) : null}
            </div>

            <div className="min-w-0">
              <label htmlFor="analysis-max-tokens" className="block text-xs font-medium text-muted">
                {copy.analysis.maxTokensLabel}
              </label>
              <input
                id="analysis-max-tokens"
                type="text"
                inputMode="numeric"
                autoComplete="off"
                placeholder={copy.analysis.maxTokensPlaceholder}
                aria-invalid={errors.maxTokens ? 'true' : undefined}
                className="mt-1.5 w-full rounded-[10px] border border-border bg-page px-3 py-2 font-mono text-xs tabular-nums text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                {...register('maxTokens')}
              />
              {errors.maxTokens ? (
                <p className="mt-1 text-xs text-danger">{errors.maxTokens.message}</p>
              ) : (
                <p className="mt-1 text-[11px] text-faint">{copy.analysis.maxTokensHint}</p>
              )}
            </div>
          </div>

          {submitError ? (
            <div
              role="alert"
              aria-live="polite"
              className="flex items-start gap-2 rounded-[12px] border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-2.5 text-xs text-bannerErrorTitle"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
              <div className="min-w-0 space-y-0.5">
                <p className="font-medium text-ink">{submitError.message}</p>
                {submitError.code ? (
                  <p className="font-mono text-[11px] text-bannerErrorTitle">
                    {copy.errorCodeLabel}: <code translate="no">{submitError.code}</code>
                  </p>
                ) : null}
              </div>
            </div>
          ) : null}

          <div className="flex flex-wrap items-center justify-end gap-2">
            {isJobRunning ? (
              <button
                type="button"
                disabled={isCancelling}
                onClick={() => void onCancelJob()}
                className="rounded-full border border-rose-400/45 bg-rose-500/10 px-3.5 py-2 text-xs font-medium text-rose-300 transition-colors hover:bg-rose-500/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
              >
                {isCancelling ? copy.cancelling : copy.analysis.cancelJobButton}
              </button>
            ) : null}
            <button
              type="submit"
              disabled={isSubmitting || isJobRunning || calibrationSets.length === 0}
              className="inline-flex items-center gap-2 rounded-[12px] bg-accent px-4 py-2 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" aria-hidden="true" />
              <span>
                {isSubmitting ? copy.analysis.startingButton : copy.analysis.startButton}
              </span>
            </button>
          </div>
        </form>
      ) : null}

      {activeJobId ? (
        <JobProgressCard
          jobId={activeJobId}
          status={stream.status}
          progress={stream.progress}
          message={stream.message}
          bytesPerSecond={stream.bytesPerSecond}
          etaSeconds={stream.etaSeconds}
          error={stream.error}
          isLoading={stream.isLoading}
          isComplete={stream.isComplete}
          isError={stream.isError}
          isEmpty={stream.isEmpty}
        />
      ) : null}

      {setupStatus === 'ready' && analyses.length === 0 ? (
        <div className={cn(GLASS_INSET_CLASS, 'space-y-1 p-4')}>
          <p className="text-sm font-semibold text-ink">{copy.analysis.emptyAnalysesTitle}</p>
          <p className="text-xs text-muted">{copy.analysis.emptyAnalysesDescription}</p>
        </div>
      ) : null}

      {analyses.length > 0 ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div className="min-w-0 flex-1">
              <label htmlFor="analysis-selector" className="block text-xs font-medium text-muted">
                {copy.analysis.analysesListLabel}
              </label>
              <select
                id="analysis-selector"
                value={selectedAnalysisId}
                onChange={(event) => onSelectAnalysis(event.target.value)}
                className="mt-1.5 w-full max-w-md rounded-[10px] border border-border bg-page px-3 py-2 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
              >
                {analyses.map((item) => (
                  <option key={item.id} value={item.id}>
                    {artifactNameMap.get(item.artifactId) ?? item.artifactId.slice(0, 8)} ·{' '}
                    {item.tokens} tok · {item.layers.length}L
                  </option>
                ))}
              </select>
            </div>

            {selectedAnalysis ? (
              <div className="flex flex-wrap items-center gap-3 text-xs text-muted">
                <span>
                  {copy.analysis.tokensSummaryLabel}:{' '}
                  <strong className="font-mono tabular-nums text-ink">
                    {new Intl.NumberFormat(locale).format(selectedAnalysis.tokens)}
                  </strong>
                </span>
                <span>
                  {copy.analysis.layersSummaryLabel}:{' '}
                  <strong className="font-mono tabular-nums text-ink">
                    {selectedAnalysis.layers.length}
                  </strong>
                </span>
                <span>
                  {copy.analysis.configHashLabel}:{' '}
                  <code translate="no" className="font-mono text-ink">
                    {selectedAnalysis.configHash.slice(0, 8)}
                  </code>
                </span>
              </div>
            ) : null}
          </div>

          {isLoadingDetail ? (
            <div role="status" className={cn(GLASS_INSET_CLASS, 'p-4 text-xs text-muted')}>
              {copy.analysis.loadingSelectedAnalysis}
            </div>
          ) : null}

          {detailError ? (
            <div
              role="alert"
              className="rounded-[12px] border border-bannerErrorBorder bg-bannerErrorBg p-3 text-xs text-bannerErrorTitle"
            >
              {detailError.message}
            </div>
          ) : null}

          {selectedAnalysis ? (
            <>
              <LayerContributionChart
                layers={selectedAnalysis.layers}
                lowPlanLayers={lowPlanLayers}
              />

              <div className={cn(GLASS_INSET_CLASS, 'overflow-x-auto')}>
                <table
                  aria-label={copy.analysis.tableAriaLabel}
                  className="w-full min-w-[540px] border-collapse text-left text-xs"
                >
                  <thead>
                    <tr className="border-b border-white/10 text-[11px] font-medium text-faint">
                      <th scope="col" className="px-4 py-2.5">
                        {copy.analysis.colLayer}
                      </th>
                      <th scope="col" className="px-4 py-2.5 text-right">
                        {copy.analysis.colContribution}
                      </th>
                      <th scope="col" className="px-4 py-2.5">
                        {copy.analysis.colShareBar}
                      </th>
                      <th scope="col" className="px-4 py-2.5">
                        {copy.analysis.colExperts}
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5">
                    {selectedAnalysis.layers.map((row) => {
                      const ratio = Math.min(
                        100,
                        Math.max(0, Math.round((row.contribution / maxContribution) * 100)),
                      );
                      const isLow = lowPlanLayers.has(row.layer);
                      return (
                        <tr key={row.layer}>
                          <td className="px-4 py-2.5 font-mono tabular-nums text-ink">
                            <span className="inline-flex items-center gap-2">
                              <span>{row.layer}</span>
                              {isLow ? (
                                <Badge variant="warning">{copy.mixed.reasonLowContribution}</Badge>
                              ) : null}
                            </span>
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono tabular-nums text-ink">
                            {row.contribution.toFixed(4)}
                          </td>
                          <td className="px-4 py-2.5">
                            <div className="h-2 w-28 overflow-hidden rounded-full bg-raised">
                              <div
                                className={cn(
                                  'h-full rounded-full',
                                  isLow ? 'bg-warn' : 'bg-brand',
                                )}
                                style={{ width: `${ratio}%` }}
                              />
                            </div>
                          </td>
                          <td className="px-4 py-2.5 font-mono text-[11px] tabular-nums text-muted">
                            {row.expertFrequency && row.expertFrequency.length > 0 ? (
                              row.expertFrequency
                                .map(
                                  (share, idx) =>
                                    `${copy.analysis.expertPrefix}${idx}: ${Math.round(share * 100)}%`,
                                )
                                .join(' · ')
                            ) : (
                              <span>{copy.analysis.denseLayerLabel}</span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </>
          ) : null}
        </div>
      ) : null}
    </GlassPanel>
  );
}
