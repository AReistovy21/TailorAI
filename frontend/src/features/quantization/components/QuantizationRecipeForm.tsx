import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, Lock, Play, RefreshCw } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { useController, useForm } from 'react-hook-form';
import { Link } from 'react-router-dom';
import type { ModelDownloadRead } from '@/features/downloads/schemas';
import type { RegisteredEngine } from '@/features/engines/schemas';
import type { Machine } from '@/features/machines/schemas';
import { useColabGpu } from '@/features/machines/hooks/useColabGpu';
import { useColabSpecs } from '@/features/machines/hooks/useColabSpecs';
import type { ValidationErrorItem } from '@/lib/http';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { formatTypicalDuration, resolveMethodLabel } from '../format';
import type { QuantizationSubmitError } from '../hooks/useQuantizationJob';
import type { OptionsLoadStatus, QuantizationErrorState } from '../hooks/useQuantizationSetup';
import {
  buildOptionKey,
  canRunOnColabRecipe,
  COLAB_MACHINE_ID,
  createQuantizationFormSchema,
  parseOptionKey,
  type QuantizationCreate,
  type QuantizationFormValues,
  type QuantizationOption,
} from '../schemas';
import { GLASS_INSET_CLASS, GLASS_PANEL_CLASS } from '@/components/ui/GlassPanel';

export interface QuantizationRecipeFormProps {
  folderDownloads: ModelDownloadRead[];
  machines: Machine[];
  machinesAvailable: boolean;
  colabConnected?: boolean;
  onColabNotConnected?: () => void;
  selectedMachineId: string;
  onMachineChange: (machineId: string) => void;
  engines: RegisteredEngine[];
  selectedSourceModel: string;
  onSourceModelChange: (modelId: string) => void;
  selectedEngine: string;
  onEngineChange: (engine: string) => void;
  gpuArch: string;
  onGpuArchChange: (arch: string) => void;
  options: QuantizationOption[];
  optionsStatus: OptionsLoadStatus;
  optionsError: QuantizationErrorState | null;
  onRetryOptions: () => Promise<void>;
  isSubmitting: boolean;
  isJobRunning: boolean;
  submitError: QuantizationSubmitError | null;
  validationErrors: ValidationErrorItem[];
  onSubmitRecipe: (payload: QuantizationCreate) => Promise<void>;
}

const KNOWN_FORM_FIELDS = new Set<keyof QuantizationFormValues>([
  'sourceModel',
  'machineId',
  'engine',
  'method',
  'optionKey',
  'gpuArch',
  'calibrationDataset',
]);

function mapServerFieldName(loc: Array<string | number>): keyof QuantizationFormValues | null {
  const leaf = String(loc[loc.length - 1] ?? '');
  if (leaf === 'format') {
    return 'optionKey';
  }
  if (KNOWN_FORM_FIELDS.has(leaf as keyof QuantizationFormValues)) {
    return leaf as keyof QuantizationFormValues;
  }
  return null;
}

function pickDefaultMethod(options: QuantizationOption[]): string {
  const firstEnabled = options.find((opt) => opt.enabled);
  if (firstEnabled) {
    return firstEnabled.method;
  }
  return options[0]?.method ?? '';
}

export function QuantizationRecipeForm({
  folderDownloads,
  machines,
  machinesAvailable,
  colabConnected = false,
  onColabNotConnected,
  selectedMachineId,
  onMachineChange,
  engines,
  selectedSourceModel,
  onSourceModelChange,
  selectedEngine,
  onEngineChange,
  gpuArch,
  onGpuArchChange,
  options,
  optionsStatus,
  optionsError,
  onRetryOptions,
  isSubmitting,
  isJobRunning,
  submitError,
  validationErrors,
  onSubmitRecipe,
}: QuantizationRecipeFormProps) {
  const t = useT();
  const colabSpecs = useColabSpecs({
    enabled: colabConnected,
    onNotConnected: onColabNotConnected,
  });
  const colabGpu = useColabGpu(colabSpecs.eligibleGpus, colabSpecs.status === 'ready');

  const visibleOptions = options;

  const schema = useMemo(
    () => createQuantizationFormSchema(t, visibleOptions, colabConnected && folderDownloads.length === 0),
    [t, visibleOptions, colabConnected, folderDownloads.length],
  );

  const distinctMethods = useMemo(() => {
    const seen = new Map<string, string>();
    for (const opt of visibleOptions) {
      if (!seen.has(opt.method)) {
        seen.set(opt.method, resolveMethodLabel(opt.method, opt.label));
      }
    }
    return Array.from(seen.entries(), ([method, label]) => ({ method, label }));
  }, [visibleOptions]);

  const [selectedMethod, setSelectedMethod] = useState('');

  const {
    control,
    register,
    handleSubmit,
    watch,
    setValue,
    setError,
    formState: { errors },
  } = useForm<QuantizationFormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      sourceModel: selectedSourceModel,
      machineId: selectedMachineId,
      engine: selectedEngine,
      method: '',
      optionKey: '',
      gpuArch,
      calibrationDataset: '',
    },
  });

  const { field: sourceModelField } = useController({
    name: 'sourceModel',
    control,
  });

  const { field: optionKeyField } = useController({
    name: 'optionKey',
    control,
  });

  useEffect(() => {
    setValue('sourceModel', selectedSourceModel, { shouldValidate: false });
  }, [selectedSourceModel, setValue]);

  useEffect(() => {
    if (!colabConnected && folderDownloads.length > 0) {
      const existsInFolders = folderDownloads.some((item) => item.modelId === selectedSourceModel);
      if (!existsInFolders) {
        onSourceModelChange(folderDownloads[0]!.modelId);
      }
    }
  }, [colabConnected, folderDownloads, selectedSourceModel, onSourceModelChange]);

  useEffect(() => {
    setValue('machineId', selectedMachineId, { shouldValidate: false });
  }, [selectedMachineId, setValue]);

  useEffect(() => {
    setValue('engine', selectedEngine, { shouldValidate: false });
  }, [selectedEngine, setValue]);

  useEffect(() => {
    setValue('gpuArch', gpuArch, { shouldValidate: false });
  }, [gpuArch, setValue]);

  // Derive method and default option synchronously during render so radios and
  // calibration availability never commit an out-of-sync intermediate frame.
  const effectiveMethod = useMemo(() => {
    if (selectedMethod && distinctMethods.some((item) => item.method === selectedMethod)) {
      return selectedMethod;
    }
    return pickDefaultMethod(visibleOptions);
  }, [selectedMethod, distinctMethods, visibleOptions]);

  useEffect(() => {
    if (selectedMethod !== effectiveMethod) {
      setSelectedMethod(effectiveMethod);
    }
  }, [selectedMethod, effectiveMethod]);

  useEffect(() => {
    setValue('method', effectiveMethod, { shouldValidate: false });
  }, [effectiveMethod, setValue]);

  const methodOptions = useMemo(() => {
    if (!effectiveMethod) {
      return visibleOptions;
    }
    return visibleOptions.filter((opt) => opt.method === effectiveMethod);
  }, [visibleOptions, effectiveMethod]);

  const effectiveOptionKey = useMemo(() => {
    const parsed = parseOptionKey(optionKeyField.value);
    const matchingEnabled = parsed
      ? methodOptions.find(
          (opt) => opt.method === parsed.method && opt.format === parsed.format && opt.enabled,
        )
      : undefined;
    if (matchingEnabled) {
      return buildOptionKey(matchingEnabled.method, matchingEnabled.format);
    }
    const firstEnabled = methodOptions.find((opt) => opt.enabled);
    return firstEnabled ? buildOptionKey(firstEnabled.method, firstEnabled.format) : '';
  }, [methodOptions, optionKeyField.value]);

  useEffect(() => {
    if (optionKeyField.value !== effectiveOptionKey) {
      setValue('optionKey', effectiveOptionKey, { shouldValidate: false });
    }
  }, [optionKeyField.value, effectiveOptionKey, setValue]);

  useEffect(() => {
    for (const item of validationErrors) {
      const target = mapServerFieldName(item.loc);
      if (target) {
        setError(target, { type: 'server', message: item.msg });
      }
    }
  }, [validationErrors, setError]);

  const selectedOption = useMemo(() => {
    const parsed = parseOptionKey(effectiveOptionKey);
    if (!parsed) {
      return null;
    }
    return (
      visibleOptions.find((opt) => opt.method === parsed.method && opt.format === parsed.format) ??
      null
    );
  }, [visibleOptions, effectiveOptionKey]);

  const calibrationDisabled = !selectedOption || selectedOption.calibration === 'none';
  const watchedCalibrationDataset = watch('calibrationDataset') ?? '';
  const willRunOnColab = useMemo(() => {
    const parsed = parseOptionKey(effectiveOptionKey);
    const method = selectedOption?.method ?? parsed?.method ?? effectiveMethod;
    const format = selectedOption?.format ?? parsed?.format ?? '';
    return canRunOnColabRecipe({
      colabConnected,
      sourceModel: sourceModelField.value,
      method,
      format,
      calibrationDataset: calibrationDisabled ? '' : watchedCalibrationDataset,
    });
  }, [
    colabConnected,
    sourceModelField.value,
    selectedOption,
    effectiveOptionKey,
    effectiveMethod,
    calibrationDisabled,
    watchedCalibrationDataset,
  ]);
  const fallbackSingleOption =
    !selectedOption && methodOptions.length === 1 ? (methodOptions[0] ?? null) : null;

  const outputKind = useMemo(() => {
    if (selectedOption) {
      return selectedOption.output;
    }
    if (optionsStatus !== 'ready' || methodOptions.length === 0) {
      return null;
    }
    const firstOutput = methodOptions[0]!.output;
    return methodOptions.every((opt) => opt.output === firstOutput) ? firstOutput : null;
  }, [selectedOption, optionsStatus, methodOptions]);

  const onSubmit = handleSubmit(async (values) => {
    const parsed = parseOptionKey(values.optionKey);
    if (!parsed) {
      return;
    }
    const effectiveCalibration = calibrationDisabled ? '' : values.calibrationDataset.trim();
    const runOnColab = canRunOnColabRecipe({
      colabConnected,
      sourceModel: values.sourceModel,
      method: parsed.method,
      format: parsed.format,
      calibrationDataset: effectiveCalibration,
    });

    const payload: QuantizationCreate = {
      sourceModel: values.sourceModel.trim(),
      method: parsed.method,
      format: parsed.format,
      engine: values.engine,
    };
    if (runOnColab) {
      payload.machineId = COLAB_MACHINE_ID;
      if (colabGpu.selectedAccelerator) {
        payload.accelerator = colabGpu.selectedAccelerator;
      }
    } else {
      if (machinesAvailable && values.machineId.trim().length > 0) {
        payload.machineId = values.machineId.trim();
      }
      if (effectiveCalibration.length > 0) {
        payload.calibrationDataset = effectiveCalibration;
      }
      const trimmedGpu = values.gpuArch.trim();
      if (trimmedGpu.length > 0) {
        payload.gpuArch = trimmedGpu;
      }
    }
    await onSubmitRecipe(payload);
  });

  const machineRegister = register('machineId', {
    onChange: (event: React.ChangeEvent<HTMLSelectElement>) => {
      onMachineChange(event.target.value);
    },
  });
  const engineRegister = register('engine', {
    onChange: (event: React.ChangeEvent<HTMLSelectElement>) => {
      onEngineChange(event.target.value);
    },
  });
  const methodRegister = register('method', {
    onChange: (event: React.ChangeEvent<HTMLSelectElement>) => {
      setSelectedMethod(event.target.value);
    },
  });
  const gpuArchRegister = register('gpuArch', {
    onChange: (event: React.ChangeEvent<HTMLInputElement>) => {
      onGpuArchChange(event.target.value);
    },
  });

  const isBusy = isSubmitting || isJobRunning;

  const calibrationPlaceholder = calibrationDisabled
    ? t.quantization.calibrationNonePlaceholder.replace(
        '{format}',
        selectedOption?.format ?? fallbackSingleOption?.format ?? '',
      )
    : t.quantization.calibrationPlaceholder;

  const calibrationHint = calibrationDisabled
    ? t.quantization.calibrationNoneHint
    : selectedOption?.calibration === 'required'
      ? t.quantization.calibrationRequiredHint
      : t.quantization.calibrationOptionalHint;

  const summaryText =
    selectedOption && selectedOption.enabled
      ? t.quantization.selectedSummaryTemplate
          .replace('{format}', selectedOption.format)
          .replace('{engine}', selectedEngine)
          .replace('{method}', resolveMethodLabel(selectedOption.method, selectedOption.label))
      : null;

  const selectedHardwareMachine = machines.find((machine) => machine.id === selectedMachineId);
  const hardwareMachineName = selectedHardwareMachine
    ? selectedHardwareMachine.isLocal
      ? t.quantization.localMachineShort
      : selectedHardwareMachine.name
    : t.quantization.localMachineShort;

  const whereText = willRunOnColab
    ? colabGpu.selectedChoice === 'CPU'
      ? t.quantization.willRunOnColabCpu
      : t.quantization.willRunOnColabGpu.replace('{gpu}', colabGpu.selectedChoice)
    : t.quantization.willRunOnMachine.replace('{machine}', hardwareMachineName);

  return (
    <div className="space-y-2.5">
      <form
        onSubmit={(event) => void onSubmit(event)}
        noValidate
        className={cn(GLASS_PANEL_CLASS, 'space-y-5 p-6')}
      >
        <div>
          <h2 className="text-[17px] font-semibold tracking-tight text-ink">
            {t.quantization.recipeHeading}
          </h2>
          <p className="mt-0.5 text-xs text-muted">{t.quantization.recipeSubtitle}</p>
        </div>

        <div>
          <label htmlFor="quant-source-model" className="block text-xs font-medium text-muted">
            {t.quantization.sourceModelLabel}
          </label>
          {colabConnected ? (
            <>
              <input
                id="quant-source-model"
                type="text"
                name={sourceModelField.name}
                value={sourceModelField.value}
                onBlur={sourceModelField.onBlur}
                onChange={(event) => {
                  sourceModelField.onChange(event.target.value);
                  onSourceModelChange(event.target.value);
                }}
                list={folderDownloads.length > 0 ? 'quant-colab-model-suggestions' : undefined}
                autoComplete="off"
                spellCheck={false}
                placeholder={t.quantization.colabModelPlaceholder}
                aria-invalid={errors.sourceModel ? 'true' : undefined}
                className={cn(
                  GLASS_INSET_CLASS,
                  'mt-1.5 w-full px-3.5 py-2.5 font-mono text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                )}
              />
              {folderDownloads.length > 0 ? (
                <datalist id="quant-colab-model-suggestions">
                  {folderDownloads.map((download) => (
                    <option key={download.id} value={download.modelId} />
                  ))}
                </datalist>
              ) : null}
              <p className="mt-1.5 text-[11px] text-muted">{t.quantization.colabModelHint}</p>
            </>
          ) : folderDownloads.length === 0 ? (
            <div className={cn(GLASS_INSET_CLASS, 'mt-1.5 flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5 text-xs text-muted')}>
              <span>{t.quantization.noLocalFoldersInline}</span>
              <Link
                to="/setup"
                className="font-semibold text-accent hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                {t.quantization.goToModels}
              </Link>
            </div>
          ) : (
            <select
              id="quant-source-model"
              name={sourceModelField.name}
              value={sourceModelField.value}
              onBlur={sourceModelField.onBlur}
              onChange={(event) => {
                sourceModelField.onChange(event.target.value);
                onSourceModelChange(event.target.value);
              }}
              aria-invalid={errors.sourceModel ? 'true' : undefined}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
              style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
            >
              {folderDownloads.map((download) => (
                <option key={download.id} value={download.modelId}>
                  {download.modelId}
                </option>
              ))}
            </select>
          )}
          {errors.sourceModel ? (
            <p className="mt-1.5 text-xs text-danger">{errors.sourceModel.message}</p>
          ) : null}
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
          <div className="min-w-0">
            <label htmlFor="quant-machine" className="block text-xs font-medium text-muted">
              {t.quantization.machineLabel}
            </label>
            <select
              id="quant-machine"
              disabled={!machinesAvailable}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-65',
              )}
              style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
              {...machineRegister}
            >
              {machinesAvailable ? (
                machines.map((machine) => (
                  <option key={machine.id} value={machine.id}>
                    {machine.isLocal ? t.quantization.localMachineOption : machine.name}
                  </option>
                ))
              ) : (
                <option value="">{t.quantization.localMachineOption}</option>
              )}
            </select>
          </div>

          <div className="min-w-0">
            <label htmlFor="quant-engine" className="block text-xs font-medium text-muted">
              {t.quantization.engineLabel}
            </label>
            <select
              id="quant-engine"
              aria-invalid={errors.engine ? 'true' : undefined}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
              style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
              {...engineRegister}
            >
              {engines.map((engine) => (
                <option key={engine.name} value={engine.name}>
                  {engine.name}
                </option>
              ))}
            </select>
            {errors.engine ? (
              <p className="mt-1.5 text-xs text-danger">{errors.engine.message}</p>
            ) : null}
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
          <div className="min-w-0">
            <label htmlFor="quant-method" className="block text-xs font-medium text-muted">
              {t.quantization.methodLabel}
            </label>
            <select
              id="quant-method"
              disabled={distinctMethods.length === 0}
              value={effectiveMethod}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-65',
              )}
              style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
              {...methodRegister}
            >
              {distinctMethods.length === 0 ? (
                <option value="">{t.common.notAvailableShort}</option>
              ) : (
                distinctMethods.map((item) => (
                  <option key={item.method} value={item.method}>
                    {item.label}
                  </option>
                ))
              )}
            </select>
          </div>

          <div className="min-w-0">
            <label htmlFor="quant-gpu-arch" className="block text-xs font-medium text-muted">
              {t.quantization.gpuArchLabel}
            </label>
            <input
              id="quant-gpu-arch"
              type="text"
              autoComplete="off"
              spellCheck={false}
              placeholder={t.quantization.gpuArchPlaceholder}
              aria-invalid={errors.gpuArch ? 'true' : undefined}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2.5 font-mono text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
              {...gpuArchRegister}
            />
            {errors.gpuArch ? (
              <p className="mt-1.5 text-xs text-danger">{errors.gpuArch.message}</p>
            ) : null}
          </div>
        </div>

        <div>
          <div className="flex items-center justify-between gap-2">
            <label htmlFor="quant-calibration" className="block text-xs font-medium text-muted">
              {t.quantization.calibrationLabel}
            </label>
            <span className="text-[11px] text-faint">{calibrationHint}</span>
          </div>
          <input
            id="quant-calibration"
            type="text"
            autoComplete="off"
            spellCheck={false}
            disabled={calibrationDisabled}
            placeholder={calibrationPlaceholder}
            aria-invalid={errors.calibrationDataset ? 'true' : undefined}
            className={cn(
              GLASS_INSET_CLASS,
              'mt-1.5 w-full px-3.5 py-2.5 font-mono text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-60',
            )}
            {...register('calibrationDataset')}
          />
          {errors.calibrationDataset ? (
            <p className="mt-1.5 text-xs text-danger">{errors.calibrationDataset.message}</p>
          ) : null}
        </div>

      <fieldset className="space-y-2.5">
        <legend className="text-xs font-medium text-muted">{t.quantization.optionsLegend}</legend>

        {optionsStatus === 'loading' ? (
          <div className={cn(GLASS_INSET_CLASS, 'px-4 py-3 text-xs text-muted')}>
            {t.quantization.optionsLoading}
          </div>
        ) : null}

        {optionsStatus === 'error' && optionsError ? (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-2 rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-3 text-xs text-bannerErrorTitle"
          >
            <div className="min-w-0 space-y-0.5">
              <p>{optionsError.message}</p>
              {optionsError.code ? (
                <code translate="no" className="font-mono text-[11px] text-bannerErrorTitle/80">
                  {optionsError.code}
                </code>
              ) : null}
            </div>
            <button
              type="button"
              onClick={() => void onRetryOptions()}
              className="inline-flex items-center gap-1 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <RefreshCw className="h-3 w-3" aria-hidden="true" />
              <span>{t.common.retry}</span>
            </button>
          </div>
        ) : null}

        {optionsStatus === 'ready' && methodOptions.length === 0 ? (
          <div className={cn(GLASS_INSET_CLASS, 'px-4 py-3 text-xs text-muted')}>
            {t.quantization.optionsEmpty}
          </div>
        ) : null}

        {optionsStatus === 'ready' && methodOptions.length > 0 ? (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {methodOptions.map((option) => {
              const key = buildOptionKey(option.method, option.format);
              const isSelected = effectiveOptionKey === key;
              const isBlocked = !option.enabled;
              const description =
                t.quantization.formatDescriptions[option.format] ??
                t.quantization.calibrationBadges[option.calibration];

              return (
                <label
                  key={key}
                  className={cn(
                    'flex min-h-[96px] flex-col justify-between rounded-[14px] border p-3.5 transition-colors focus-within:ring-2 focus-within:ring-accent',
                    isBlocked
                      ? 'cursor-not-allowed border-dashed border-white/15 bg-page/40 opacity-65'
                      : isSelected
                        ? 'cursor-pointer border-accent bg-accent/10'
                        : 'cursor-pointer border-white/10 bg-page/65 hover:border-white/25',
                  )}
                >
                  <div className="flex items-start gap-2.5">
                    {isBlocked ? (
                      <>
                        <input
                          type="radio"
                          name={optionKeyField.name}
                          value={key}
                          checked={false}
                          disabled
                          readOnly
                          className="sr-only"
                        />
                        <Lock
                          className="mt-0.5 h-3.5 w-3.5 shrink-0 text-muted"
                          aria-hidden="true"
                        />
                      </>
                    ) : (
                      <input
                        type="radio"
                        name={optionKeyField.name}
                        value={key}
                        checked={isSelected}
                        onChange={() => optionKeyField.onChange(key)}
                        onBlur={optionKeyField.onBlur}
                        className="mt-0.5 h-4 w-4 shrink-0 accent-[#38bdf8]"
                      />
                    )}
                    <div className="min-w-0 flex-1">
                      <span
                        translate="no"
                        className="block font-mono text-xs font-semibold text-ink"
                      >
                        {option.format}
                      </span>
                      {isBlocked && option.blockedReason ? (
                        <p className="mt-1 break-words text-[11.5px] text-danger">
                          {option.blockedReason}
                        </p>
                      ) : (
                        <p className="mt-1 text-[11.5px] text-muted">{description}</p>
                      )}
                    </div>
                  </div>

                  <div className="mt-2 flex justify-end">
                    {isBlocked ? (
                      <span className="text-[11px] font-medium text-danger">
                        {t.quantization.blockedBadge}
                      </span>
                    ) : (
                      <span className="font-mono text-[11px] tabular-nums text-faint">
                        {formatTypicalDuration(option.typicalSeconds, t)}
                      </span>
                    )}
                  </div>
                </label>
              );
            })}
          </div>
        ) : null}

        {errors.optionKey ? (
          <p className="text-xs text-danger">{errors.optionKey.message}</p>
        ) : null}
      </fieldset>

      {outputKind ? (
        <p className="text-xs font-medium text-ink/80">
          {outputKind === 'folder'
            ? t.quantization.outputKindFolder
            : t.quantization.outputKindFile}
        </p>
      ) : null}

      {summaryText ? (
        <p className="flex items-center gap-2 text-xs text-emerald-300">
          <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-400" aria-hidden="true" />
          <span>{summaryText}</span>
        </p>
      ) : null}

      {submitError ? (
        <div
          role="alert"
          aria-live="polite"
          className="space-y-1.5 rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg p-3.5 text-xs text-bannerErrorTitle"
        >
          <div className="flex items-start gap-2">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <div className="min-w-0 space-y-1">
              <p className="font-medium text-ink">{submitError.message}</p>
              {submitError.code === 'colab_not_connected' ? (
                <p>
                  <Link
                    to="/machines"
                    className="font-semibold text-accent underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  >
                    {t.quantization.connectColabLink}
                  </Link>
                </p>
              ) : null}
              {submitError.code ? (
                <p className="font-mono text-[11px] text-bannerErrorTitle">
                  {t.quantization.errorCodeLabel}:{' '}
                  <code translate="no">{submitError.code}</code>
                </p>
              ) : null}
              {submitError.serverMessage && submitError.serverMessage !== submitError.message ? (
                <p className="break-words text-bannerErrorTitle">{submitError.serverMessage}</p>
              ) : null}
            </div>
          </div>
        </div>
      ) : null}

      <button
        type="submit"
        disabled={isBusy}
        className="inline-flex w-full items-center justify-center gap-2 rounded-[14px] bg-accent px-4 py-3 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50"
      >
        <Play className="h-3.5 w-3.5" aria-hidden="true" />
        <span>
          {isSubmitting ? t.quantization.submittingButton : t.quantization.submitButton}
        </span>
      </button>
    </form>
      <p aria-live="polite" className="px-2 text-xs text-muted">
        {whereText}
      </p>
    </div>
  );
}
