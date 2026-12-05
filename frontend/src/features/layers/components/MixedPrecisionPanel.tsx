import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, Play, SlidersHorizontal } from 'lucide-react';
import { useEffect, useMemo } from 'react';
import { useForm } from 'react-hook-form';
import { Link } from 'react-router-dom';
import { Badge } from '@/components/ui/badge';
import { GLASS_INSET_CLASS, GlassPanel } from '@/components/ui/GlassPanel';
import type { ModelDownloadRead } from '@/features/downloads/schemas';
import type { RegisteredEngine } from '@/features/engines/schemas';
import { JobProgressCard } from '@/features/jobs/components/JobProgressCard';
import type { UseJobStreamResult } from '@/features/jobs/hooks/useJobStream';
import type { Machine } from '@/features/machines/schemas';
import type { Artifact, QuantizationOption } from '@/features/quantization/schemas';
import type { ValidationErrorItem } from '@/lib/http';
import { getLocale, useLanguage } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import type { LayersDomainError } from '../api';
import type { EditableMixedRule } from '../hooks/useMixedPrecision';
import { getLayersCopy, type LayersDictionary } from '../i18n';
import {
  ALLOWED_OVERRIDE_BITS,
  BASE_BITS_VALUES,
  type CalibrationSet,
  createMixedPlanFormSchema,
  createMixedQuantizeFormSchema,
  type LayerAnalysis,
  LOW_BITS_VALUES,
  type MixedPlan,
  type MixedPlanCreate,
  type MixedPlanFormValues,
  type MixedQuantizeFormValues,
  type QuantizationWithOverridesCreate,
  SENSITIVE_BITS_VALUES,
  type TensorOverrides,
} from '../schemas';

export interface MixedPrecisionPanelProps {
  analyses: LayerAnalysis[];
  selectedAnalysisId: string;
  artifacts: Artifact[];
  calibrationSets: CalibrationSet[];
  isPreviewing: boolean;
  previewError: LayersDomainError | null;
  previewValidationErrors: ValidationErrorItem[];
  plan: MixedPlan | null;
  editableRules: EditableMixedRule[];
  activeTensorOverrides: TensorOverrides;
  onPreviewPlan: (input: MixedPlanCreate) => Promise<void>;
  onToggleRule: (index: number) => void;
  onChangeRuleBits: (index: number, bits: number) => void;
  quantizeSetupStatus: 'loading' | 'ready' | 'error';
  folderDownloads: ModelDownloadRead[];
  engines: RegisteredEngine[];
  machines: Machine[];
  selectedEngine: string;
  onSelectEngine: (engine: string) => void;
  selectedMachineId: string;
  onSelectMachineId: (machineId: string) => void;
  ggufOptions: QuantizationOption[];
  isLoadingOptions: boolean;
  isStartingQuantization: boolean;
  quantizeError: LayersDomainError | null;
  quantizeValidationErrors: ValidationErrorItem[];
  quantizeJobId: string | null;
  isCancellingQuantize: boolean;
  quantizeStream: UseJobStreamResult;
  onSubmitQuantization: (
    params: Omit<QuantizationWithOverridesCreate, 'method' | 'tensorOverrides'>,
  ) => Promise<void>;
  onCancelQuantizeJob: () => Promise<void>;
}

const KNOWN_PLAN_FIELDS = new Set<keyof MixedPlanFormValues>([
  'analysisId',
  'baseBits',
  'lowBits',
  'lowSharePercent',
  'sensitiveBits',
]);

function mapPlanField(loc: Array<string | number>): keyof MixedPlanFormValues | null {
  const leaf = String(loc[loc.length - 1] ?? '');
  return KNOWN_PLAN_FIELDS.has(leaf as keyof MixedPlanFormValues)
    ? (leaf as keyof MixedPlanFormValues)
    : null;
}

const KNOWN_QUANT_FIELDS = new Set<keyof MixedQuantizeFormValues>([
  'sourceModel',
  'engine',
  'format',
  'calibrationDataset',
  'machineId',
]);

function mapQuantField(loc: Array<string | number>): keyof MixedQuantizeFormValues | null {
  const leaf = String(loc[loc.length - 1] ?? '');
  return KNOWN_QUANT_FIELDS.has(leaf as keyof MixedQuantizeFormValues)
    ? (leaf as keyof MixedQuantizeFormValues)
    : null;
}

interface MixedQuantizeFormProps {
  copy: LayersDictionary;
  quantizeSetupStatus: 'loading' | 'ready' | 'error';
  folderDownloads: ModelDownloadRead[];
  engines: RegisteredEngine[];
  machines: Machine[];
  calibrationSets: CalibrationSet[];
  defaultSourceModel: string;
  defaultCalibrationDataset: string;
  selectedEngine: string;
  onSelectEngine: (engine: string) => void;
  selectedMachineId: string;
  onSelectMachineId: (machineId: string) => void;
  ggufOptions: QuantizationOption[];
  isLoadingOptions: boolean;
  isStartingQuantization: boolean;
  isQuantRunning: boolean;
  isCancellingQuantize: boolean;
  quantizeError: LayersDomainError | null;
  quantizeValidationErrors: ValidationErrorItem[];
  onSubmitQuantization: (
    params: Omit<QuantizationWithOverridesCreate, 'method' | 'tensorOverrides'>,
  ) => Promise<void>;
  onCancelQuantizeJob: () => Promise<void>;
}

function MixedQuantizeForm({
  copy,
  quantizeSetupStatus,
  folderDownloads,
  engines,
  machines,
  calibrationSets,
  defaultSourceModel,
  defaultCalibrationDataset,
  selectedEngine,
  onSelectEngine,
  selectedMachineId,
  onSelectMachineId,
  ggufOptions,
  isLoadingOptions,
  isStartingQuantization,
  isQuantRunning,
  isCancellingQuantize,
  quantizeError,
  quantizeValidationErrors,
  onSubmitQuantization,
  onCancelQuantizeJob,
}: MixedQuantizeFormProps) {
  const quantSchema = useMemo(() => createMixedQuantizeFormSchema(copy), [copy]);
  const defaultFormat = ggufOptions[0]?.format ?? '';

  const quantForm = useForm<MixedQuantizeFormValues>({
    resolver: zodResolver(quantSchema),
    defaultValues: {
      sourceModel: defaultSourceModel,
      engine: selectedEngine,
      format: defaultFormat,
      calibrationDataset: defaultCalibrationDataset,
      machineId: selectedMachineId,
    },
  });

  useEffect(() => {
    const valid = new Set(folderDownloads.map((d) => d.modelId));
    if (!valid.has(quantForm.getValues('sourceModel')) && defaultSourceModel) {
      quantForm.setValue('sourceModel', defaultSourceModel, { shouldValidate: false });
    }
  }, [folderDownloads, defaultSourceModel, quantForm]);

  useEffect(() => {
    quantForm.setValue('engine', selectedEngine, { shouldValidate: false });
  }, [selectedEngine, quantForm]);

  useEffect(() => {
    quantForm.setValue('machineId', selectedMachineId, { shouldValidate: false });
  }, [selectedMachineId, quantForm]);

  useEffect(() => {
    const valid = new Set(ggufOptions.map((o) => o.format));
    if (!valid.has(quantForm.getValues('format')) && defaultFormat) {
      quantForm.setValue('format', defaultFormat, { shouldValidate: false });
    }
  }, [ggufOptions, defaultFormat, quantForm]);

  useEffect(() => {
    if (!quantForm.getValues('calibrationDataset') && defaultCalibrationDataset) {
      quantForm.setValue('calibrationDataset', defaultCalibrationDataset, {
        shouldValidate: false,
      });
    }
  }, [defaultCalibrationDataset, quantForm]);

  useEffect(() => {
    for (const item of quantizeValidationErrors) {
      const field = mapQuantField(item.loc);
      if (field) {
        quantForm.setError(field, { type: 'server', message: item.msg });
      }
    }
  }, [quantizeValidationErrors, quantForm]);

  const handleQuantSubmit = async (values: MixedQuantizeFormValues) => {
    await onSubmitQuantization({
      sourceModel: values.sourceModel,
      engine: values.engine,
      format: values.format,
      calibrationDataset:
        values.calibrationDataset.trim().length > 0 ? values.calibrationDataset.trim() : null,
      machineId: values.machineId.trim().length > 0 ? values.machineId.trim() : null,
    });
  };

  return (
    <form
      onSubmit={(event) => void quantForm.handleSubmit(handleQuantSubmit)(event)}
      noValidate
      className={cn(GLASS_INSET_CLASS, 'space-y-4 p-4')}
    >
      <div>
        <h3 className="text-xs font-semibold text-ink">{copy.mixed.quantizeHeading}</h3>
        <p className="mt-0.5 text-[11px] text-muted">{copy.mixed.quantizeSubtitle}</p>
      </div>

      {quantizeSetupStatus === 'loading' ? (
        <p className="text-xs text-muted">{copy.mixed.loadingQuantizeSetup}</p>
      ) : quantizeSetupStatus === 'error' ? (
        <p role="alert" className="text-xs text-danger">
          {copy.mixed.quantizeErrorFallback}
        </p>
      ) : folderDownloads.length === 0 ? (
        <p className="text-xs text-muted">{copy.mixed.noFolderDownloads}</p>
      ) : (
        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-5">
          <div className="min-w-0">
            <label htmlFor="mixed-source-model" className="block text-xs font-medium text-muted">
              {copy.mixed.sourceModelLabel}
            </label>
            <select
              id="mixed-source-model"
              aria-invalid={quantForm.formState.errors.sourceModel ? 'true' : undefined}
              className="mt-1.5 w-full rounded-[10px] border border-border bg-page px-3 py-2 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
              {...quantForm.register('sourceModel')}
            >
              {folderDownloads.map((dl) => (
                <option key={dl.id} value={dl.modelId}>
                  {dl.modelId}
                </option>
              ))}
            </select>
            {quantForm.formState.errors.sourceModel ? (
              <p className="mt-1 text-xs text-danger">
                {quantForm.formState.errors.sourceModel.message}
              </p>
            ) : null}
          </div>

          <div className="min-w-0">
            <label htmlFor="mixed-engine" className="block text-xs font-medium text-muted">
              {copy.mixed.engineLabel}
            </label>
            <select
              id="mixed-engine"
              aria-invalid={quantForm.formState.errors.engine ? 'true' : undefined}
              className="mt-1.5 w-full rounded-[10px] border border-border bg-page px-3 py-2 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
              {...quantForm.register('engine', {
                onChange: (event: React.ChangeEvent<HTMLSelectElement>) =>
                  onSelectEngine(event.target.value),
              })}
            >
              {engines.map((eng) => (
                <option key={eng.name} value={eng.name}>
                  {eng.name}
                </option>
              ))}
            </select>
            {quantForm.formState.errors.engine ? (
              <p className="mt-1 text-xs text-danger">
                {quantForm.formState.errors.engine.message}
              </p>
            ) : null}
          </div>

          <div className="min-w-0">
            <label htmlFor="mixed-format" className="block text-xs font-medium text-muted">
              {copy.mixed.formatLabel}
            </label>
            <select
              id="mixed-format"
              disabled={isLoadingOptions || ggufOptions.length === 0}
              aria-invalid={quantForm.formState.errors.format ? 'true' : undefined}
              className="mt-1.5 w-full rounded-[10px] border border-border bg-page px-3 py-2 font-mono text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
              style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
              {...quantForm.register('format')}
            >
              {ggufOptions.length === 0 ? (
                <option value="">{copy.notAvailable}</option>
              ) : (
                ggufOptions.map((opt) => (
                  <option key={opt.format} value={opt.format}>
                    {opt.format}
                  </option>
                ))
              )}
            </select>
            {quantForm.formState.errors.format ? (
              <p className="mt-1 text-xs text-danger">
                {quantForm.formState.errors.format.message}
              </p>
            ) : !isLoadingOptions && ggufOptions.length === 0 ? (
              <p className="mt-1 text-[11px] text-muted">{copy.mixed.noGgufOptions}</p>
            ) : null}
          </div>

          <div className="min-w-0">
            <label htmlFor="mixed-cal-dataset" className="block text-xs font-medium text-muted">
              {copy.mixed.calibrationDatasetLabel}
            </label>
            <select
              id="mixed-cal-dataset"
              className="mt-1.5 w-full rounded-[10px] border border-border bg-page px-3 py-2 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
              {...quantForm.register('calibrationDataset')}
            >
              <option value="">{copy.mixed.calibrationDatasetNone}</option>
              {calibrationSets.map((set) => (
                <option key={set.id} value={set.name}>
                  {set.name}
                </option>
              ))}
            </select>
          </div>

          <div className="min-w-0">
            <label htmlFor="mixed-machine" className="block text-xs font-medium text-muted">
              {copy.mixed.machineLabel}
            </label>
            <select
              id="mixed-machine"
              className="mt-1.5 w-full rounded-[10px] border border-border bg-page px-3 py-2 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
              {...quantForm.register('machineId', {
                onChange: (event: React.ChangeEvent<HTMLSelectElement>) =>
                  onSelectMachineId(event.target.value),
              })}
            >
              {machines.length === 0 ? (
                <option value="">{copy.mixed.localMachineShort}</option>
              ) : (
                machines.map((machine) => (
                  <option key={machine.id} value={machine.id}>
                    {machine.isLocal ? copy.mixed.localMachineShort : machine.name}
                  </option>
                ))
              )}
            </select>
          </div>
        </div>
      )}

      {quantizeError ? (
        <div
          role="alert"
          aria-live="polite"
          className="flex items-start gap-2 rounded-[12px] border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-2.5 text-xs text-bannerErrorTitle"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
          <div className="min-w-0 space-y-0.5">
            <p className="font-medium text-ink">{quantizeError.message}</p>
            {quantizeError.code ? (
              <p className="font-mono text-[11px] text-bannerErrorTitle">
                {copy.errorCodeLabel}: <code translate="no">{quantizeError.code}</code>
              </p>
            ) : null}
          </div>
        </div>
      ) : null}

      <div className="flex flex-wrap items-center justify-end gap-2">
        {isQuantRunning ? (
          <button
            type="button"
            disabled={isCancellingQuantize}
            onClick={() => void onCancelQuantizeJob()}
            className="rounded-full border border-rose-400/45 bg-rose-500/10 px-3.5 py-2 text-xs font-medium text-rose-300 transition-colors hover:bg-rose-500/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            {isCancellingQuantize ? copy.cancelling : copy.mixed.cancelQuantizeButton}
          </button>
        ) : null}
        <button
          type="submit"
          disabled={
            isStartingQuantization ||
            isQuantRunning ||
            folderDownloads.length === 0 ||
            ggufOptions.length === 0
          }
          className="inline-flex items-center gap-2 rounded-[12px] bg-accent px-4 py-2 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Play className="h-3.5 w-3.5" aria-hidden="true" />
          <span>
            {isStartingQuantization
              ? copy.mixed.startingQuantizeButton
              : copy.mixed.startQuantizeButton}
          </span>
        </button>
      </div>
    </form>
  );
}

function parseBaseBits(raw: string): 3 | 4 | 5 | 6 {
  const n = Number(raw);
  if (n === 3 || n === 4 || n === 5 || n === 6) {
    return n;
  }
  return 4;
}

function parseLowBits(raw: string): 2 | 3 | 4 | 5 {
  const n = Number(raw);
  if (n === 2 || n === 3 || n === 4 || n === 5) {
    return n;
  }
  return 3;
}

function parseSensitiveBits(raw: string): 6 | 8 {
  return Number(raw) === 6 ? 6 : 8;
}

export function MixedPrecisionPanel({
  analyses,
  selectedAnalysisId,
  artifacts,
  calibrationSets,
  isPreviewing,
  previewError,
  previewValidationErrors,
  plan,
  editableRules,
  activeTensorOverrides,
  onPreviewPlan,
  onToggleRule,
  onChangeRuleBits,
  quantizeSetupStatus,
  folderDownloads,
  engines,
  machines,
  selectedEngine,
  onSelectEngine,
  selectedMachineId,
  onSelectMachineId,
  ggufOptions,
  isLoadingOptions,
  isStartingQuantization,
  quantizeError,
  quantizeValidationErrors,
  quantizeJobId,
  isCancellingQuantize,
  quantizeStream,
  onSubmitQuantization,
  onCancelQuantizeJob,
}: MixedPrecisionPanelProps) {
  const { language } = useLanguage();
  const copy = useMemo(() => getLayersCopy(language), [language]);
  const locale = getLocale(language);
  const planSchema = useMemo(() => createMixedPlanFormSchema(copy), [copy]);

  const planForm = useForm<MixedPlanFormValues>({
    resolver: zodResolver(planSchema),
    defaultValues: {
      analysisId: selectedAnalysisId,
      baseBits: '4',
      lowBits: '3',
      lowSharePercent: '25',
      sensitiveBits: '8',
    },
  });

  useEffect(() => {
    if (selectedAnalysisId) {
      planForm.setValue('analysisId', selectedAnalysisId, { shouldValidate: false });
    }
  }, [selectedAnalysisId, planForm]);

  useEffect(() => {
    for (const item of previewValidationErrors) {
      const field = mapPlanField(item.loc);
      if (field) {
        planForm.setError(field, { type: 'server', message: item.msg });
      }
    }
  }, [previewValidationErrors, planForm]);

  const defaultSourceModel = useMemo(() => {
    const activeAnalysis = analyses.find((a) => a.id === selectedAnalysisId);
    const artifact = activeAnalysis
      ? artifacts.find((art) => art.id === activeAnalysis.artifactId)
      : undefined;
    if (artifact && folderDownloads.some((dl) => dl.modelId === artifact.sourceModel)) {
      return artifact.sourceModel;
    }
    return folderDownloads[0]?.modelId ?? '';
  }, [analyses, selectedAnalysisId, artifacts, folderDownloads]);

  const defaultCalibrationDataset = useMemo(() => {
    const activeAnalysis = analyses.find((a) => a.id === selectedAnalysisId);
    const matched = activeAnalysis
      ? calibrationSets.find((set) => set.id === activeAnalysis.calibrationSetId)
      : undefined;
    return matched?.name ?? calibrationSets[0]?.name ?? '';
  }, [analyses, selectedAnalysisId, calibrationSets]);

  const handlePlanSubmit = async (values: MixedPlanFormValues) => {
    await onPreviewPlan({
      analysisId: values.analysisId,
      baseBits: parseBaseBits(values.baseBits),
      lowBits: parseLowBits(values.lowBits),
      lowSharePercent: Number(values.lowSharePercent),
      sensitiveBits: parseSensitiveBits(values.sensitiveBits),
    });
  };

  const isQuantRunning =
    quantizeJobId !== null &&
    !quantizeStream.isComplete &&
    !quantizeStream.isError &&
    quantizeStream.status !== 'failed' &&
    quantizeStream.status !== 'cancelled' &&
    quantizeStream.status !== 'succeeded';

  const isQuantSucceeded =
    quantizeStream.isComplete || quantizeStream.status === 'succeeded';

  const activeOverridesCount = Object.keys(activeTensorOverrides).length;

  return (
    <GlassPanel aria-labelledby="layers-mixed-heading" className="space-y-5">
      <div>
        <h2
          id="layers-mixed-heading"
          className="text-[17px] font-semibold tracking-tight text-ink"
        >
          {copy.mixed.heading}
        </h2>
        <p className="mt-0.5 text-xs text-muted">{copy.mixed.subtitle}</p>
      </div>

      {analyses.length === 0 ? (
        <div className={cn(GLASS_INSET_CLASS, 'p-4 text-xs text-muted')}>
          {copy.mixed.noAnalysisHint}
        </div>
      ) : (
        <>
          <form
            onSubmit={(event) => void planForm.handleSubmit(handlePlanSubmit)(event)}
            noValidate
            className={cn(GLASS_INSET_CLASS, 'space-y-4 p-4')}
          >
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <div className="min-w-0 lg:col-span-1">
                <label htmlFor="mixed-analysis-id" className="block text-xs font-medium text-muted">
                  {copy.mixed.analysisLabel}
                </label>
                <select
                  id="mixed-analysis-id"
                  aria-invalid={planForm.formState.errors.analysisId ? 'true' : undefined}
                  className="mt-1.5 w-full rounded-[10px] border border-border bg-page px-3 py-2 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
                  {...planForm.register('analysisId')}
                >
                  {analyses.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.id.slice(0, 8)} ({item.layers.length}L)
                    </option>
                  ))}
                </select>
                {planForm.formState.errors.analysisId ? (
                  <p className="mt-1 text-xs text-danger">
                    {planForm.formState.errors.analysisId.message}
                  </p>
                ) : null}
              </div>

              <div className="min-w-0">
                <label htmlFor="mixed-base-bits" className="block text-xs font-medium text-muted">
                  {copy.mixed.baseBitsLabel}
                </label>
                <select
                  id="mixed-base-bits"
                  className="mt-1.5 w-full rounded-[10px] border border-border bg-page px-3 py-2 font-mono text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
                  {...planForm.register('baseBits')}
                >
                  {BASE_BITS_VALUES.map((bits) => (
                    <option key={bits} value={String(bits)}>
                      {bits} {copy.mixed.bitsUnit}
                    </option>
                  ))}
                </select>
              </div>

              <div className="min-w-0">
                <label htmlFor="mixed-low-bits" className="block text-xs font-medium text-muted">
                  {copy.mixed.lowBitsLabel}
                </label>
                <select
                  id="mixed-low-bits"
                  aria-invalid={planForm.formState.errors.lowBits ? 'true' : undefined}
                  className="mt-1.5 w-full rounded-[10px] border border-border bg-page px-3 py-2 font-mono text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
                  {...planForm.register('lowBits')}
                >
                  {LOW_BITS_VALUES.map((bits) => (
                    <option key={bits} value={String(bits)}>
                      {bits} {copy.mixed.bitsUnit}
                    </option>
                  ))}
                </select>
                {planForm.formState.errors.lowBits ? (
                  <p className="mt-1 text-xs text-danger">
                    {planForm.formState.errors.lowBits.message}
                  </p>
                ) : null}
              </div>

              <div className="min-w-0">
                <label
                  htmlFor="mixed-low-share"
                  className="block text-xs font-medium text-muted"
                >
                  {copy.mixed.lowSharePercentLabel}
                </label>
                <input
                  id="mixed-low-share"
                  type="text"
                  inputMode="numeric"
                  autoComplete="off"
                  placeholder={copy.mixed.lowSharePlaceholder}
                  aria-invalid={planForm.formState.errors.lowSharePercent ? 'true' : undefined}
                  className="mt-1.5 w-full rounded-[10px] border border-border bg-page px-3 py-2 font-mono text-xs tabular-nums text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  {...planForm.register('lowSharePercent')}
                />
                {planForm.formState.errors.lowSharePercent ? (
                  <p className="mt-1 text-xs text-danger">
                    {planForm.formState.errors.lowSharePercent.message}
                  </p>
                ) : null}
              </div>

              <div className="min-w-0">
                <label
                  htmlFor="mixed-sensitive-bits"
                  className="block text-xs font-medium text-muted"
                >
                  {copy.mixed.sensitiveBitsLabel}
                </label>
                <select
                  id="mixed-sensitive-bits"
                  className="mt-1.5 w-full rounded-[10px] border border-border bg-page px-3 py-2 font-mono text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
                  {...planForm.register('sensitiveBits')}
                >
                  {SENSITIVE_BITS_VALUES.map((bits) => (
                    <option key={bits} value={String(bits)}>
                      {bits} {copy.mixed.bitsUnit}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {previewError ? (
              <div
                role="alert"
                aria-live="polite"
                className="flex items-start gap-2 rounded-[12px] border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-2.5 text-xs text-bannerErrorTitle"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
                <div className="min-w-0 space-y-0.5">
                  <p className="font-medium text-ink">{previewError.message}</p>
                  {previewError.code ? (
                    <p className="font-mono text-[11px] text-bannerErrorTitle">
                      {copy.errorCodeLabel}: <code translate="no">{previewError.code}</code>
                    </p>
                  ) : null}
                </div>
              </div>
            ) : null}

            <div className="flex justify-end">
              <button
                type="submit"
                disabled={isPreviewing}
                className="inline-flex items-center gap-2 rounded-[12px] bg-accent px-4 py-2 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50"
              >
                <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
                <span>
                  {isPreviewing ? copy.mixed.previewingButton : copy.mixed.previewButton}
                </span>
              </button>
            </div>
          </form>

          {plan ? (
            <div className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <div className={cn(GLASS_INSET_CLASS, 'p-3.5')}>
                  <p className="text-[11px] text-muted">{copy.mixed.summaryLayersLabel}</p>
                  <p className="mt-1 font-mono text-lg font-semibold tabular-nums text-ink">
                    {plan.layers}
                  </p>
                </div>
                <div className={cn(GLASS_INSET_CLASS, 'p-3.5')}>
                  <p className="text-[11px] text-muted">{copy.mixed.summaryBaseBitsLabel}</p>
                  <p className="mt-1 font-mono text-lg font-semibold tabular-nums text-ink">
                    {plan.baseBits} {copy.mixed.bitsUnit}
                  </p>
                </div>
                <div className={cn(GLASS_INSET_CLASS, 'p-3.5')}>
                  <p className="text-[11px] text-muted">{copy.mixed.summaryEstimatedBpwLabel}</p>
                  <p className="mt-1 font-mono text-lg font-semibold tabular-nums text-accent">
                    {new Intl.NumberFormat(locale, {
                      minimumFractionDigits: 2,
                      maximumFractionDigits: 2,
                    }).format(plan.estimatedBitsPerWeight)}
                  </p>
                  <p className="mt-0.5 text-[11px] text-faint">
                    {copy.mixed.summaryEstimatedBpwNote}
                  </p>
                </div>
                <div className={cn(GLASS_INSET_CLASS, 'p-3.5')}>
                  <p className="text-[11px] text-muted">{copy.mixed.summaryOverridesCountLabel}</p>
                  <p className="mt-1 font-mono text-lg font-semibold tabular-nums text-ink">
                    {activeOverridesCount}
                  </p>
                </div>
              </div>

              <div className={cn(GLASS_INSET_CLASS, 'space-y-3 p-4')}>
                <div>
                  <h3 className="text-xs font-semibold text-ink">{copy.mixed.rulesHeading}</h3>
                  <p className="mt-0.5 text-[11px] text-muted">{copy.mixed.rulesSubtitle}</p>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full min-w-[580px] border-collapse text-left text-xs">
                    <thead>
                      <tr className="border-b border-white/10 text-[11px] font-medium text-faint">
                        <th scope="col" className="px-3 py-2">
                          {copy.mixed.colInclude}
                        </th>
                        <th scope="col" className="px-3 py-2">
                          {copy.mixed.colPattern}
                        </th>
                        <th scope="col" className="px-3 py-2">
                          {copy.mixed.colLayer}
                        </th>
                        <th scope="col" className="px-3 py-2">
                          {copy.mixed.colReason}
                        </th>
                        <th scope="col" className="px-3 py-2">
                          {copy.mixed.colBits}
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/5">
                      {editableRules.map((rule, index) => (
                        <tr key={rule.pattern}>
                          <td className="px-3 py-2">
                            <input
                              type="checkbox"
                              checked={rule.enabled}
                              aria-label={`${copy.mixed.ruleToggleAriaPrefix} ${rule.pattern}`}
                              onChange={() => onToggleRule(index)}
                              className="h-4 w-4 rounded border-border bg-page accent-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                            />
                          </td>
                          <td className="px-3 py-2 font-mono text-ink" translate="no">
                            {rule.pattern}
                          </td>
                          <td className="px-3 py-2 font-mono tabular-nums text-muted">
                            {rule.layer === null ? copy.mixed.globalLayerLabel : rule.layer}
                          </td>
                          <td className="px-3 py-2">
                            <Badge variant={rule.reason === 'sensitive' ? 'info' : 'warning'}>
                              {rule.reason === 'sensitive'
                                ? copy.mixed.reasonSensitive
                                : copy.mixed.reasonLowContribution}
                            </Badge>
                          </td>
                          <td className="px-3 py-2">
                            <select
                              aria-label={`${copy.mixed.ruleBitsAriaPrefix} ${rule.pattern}`}
                              value={String(rule.bits)}
                              disabled={!rule.enabled}
                              onChange={(event) =>
                                onChangeRuleBits(index, Number(event.target.value))
                              }
                              className="rounded-[8px] border border-border bg-page px-2 py-1 font-mono text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-45"
                              style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
                            >
                              {ALLOWED_OVERRIDE_BITS.map((bit) => (
                                <option key={bit} value={String(bit)}>
                                  {bit} {copy.mixed.bitsUnit}
                                </option>
                              ))}
                            </select>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <MixedQuantizeForm
                copy={copy}
                quantizeSetupStatus={quantizeSetupStatus}
                folderDownloads={folderDownloads}
                engines={engines}
                machines={machines}
                calibrationSets={calibrationSets}
                defaultSourceModel={defaultSourceModel}
                defaultCalibrationDataset={defaultCalibrationDataset}
                selectedEngine={selectedEngine}
                onSelectEngine={onSelectEngine}
                selectedMachineId={selectedMachineId}
                onSelectMachineId={onSelectMachineId}
                ggufOptions={ggufOptions}
                isLoadingOptions={isLoadingOptions}
                isStartingQuantization={isStartingQuantization}
                isQuantRunning={isQuantRunning}
                isCancellingQuantize={isCancellingQuantize}
                quantizeError={quantizeError}
                quantizeValidationErrors={quantizeValidationErrors}
                onSubmitQuantization={onSubmitQuantization}
                onCancelQuantizeJob={onCancelQuantizeJob}
              />

              {quantizeJobId ? (
                <div className="space-y-2">
                  <JobProgressCard
                    jobId={quantizeJobId}
                    status={quantizeStream.status}
                    progress={quantizeStream.progress}
                    message={quantizeStream.message}
                    bytesPerSecond={quantizeStream.bytesPerSecond}
                    etaSeconds={quantizeStream.etaSeconds}
                    error={quantizeStream.error}
                    isLoading={quantizeStream.isLoading}
                    isComplete={quantizeStream.isComplete}
                    isError={quantizeStream.isError}
                    isEmpty={quantizeStream.isEmpty}
                  />
                  {isQuantSucceeded ? (
                    <div className="flex flex-wrap items-center justify-between gap-2 rounded-[12px] border border-ok/30 bg-ok/10 px-4 py-2.5 text-xs text-ink">
                      <span>{copy.mixed.quantizeSucceededHint}</span>
                      <Link
                        to="/quantization"
                        className="font-semibold text-accent hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                      >
                        {copy.mixed.goToQuantizationArtifacts}
                      </Link>
                    </div>
                  ) : null}
                </div>
              ) : null}
            </div>
          ) : null}
        </>
      )}
    </GlassPanel>
  );
}
