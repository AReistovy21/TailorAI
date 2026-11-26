import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, Lock, Play, RefreshCw } from 'lucide-react';
import { useEffect, useMemo } from 'react';
import { useForm } from 'react-hook-form';
import { Badge } from '@/components/ui/badge';
import type { ModelDownloadRead } from '@/features/downloads/schemas';
import type { RegisteredEngine } from '@/features/engines/schemas';
import type { ValidationErrorItem } from '@/lib/http';
import { useT } from '@/lib/i18n';
import { formatTypicalDuration } from '../format';
import type { QuantizationSubmitError } from '../hooks/useQuantizationJob';
import type { OptionsLoadStatus, QuantizationErrorState } from '../hooks/useQuantizationSetup';
import {
  buildOptionKey,
  createQuantizationFormSchema,
  parseOptionKey,
  type QuantizationCreate,
  type QuantizationFormValues,
  type QuantizationOption,
} from '../schemas';

export interface QuantizationRecipeFormProps {
  folderDownloads: ModelDownloadRead[];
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
  'engine',
  'optionKey',
  'gpuArch',
  'calibrationDataset',
]);

function mapServerFieldName(loc: Array<string | number>): keyof QuantizationFormValues | null {
  const leaf = String(loc[loc.length - 1] ?? '');
  if (leaf === 'method' || leaf === 'format') {
    return 'optionKey';
  }
  if (KNOWN_FORM_FIELDS.has(leaf as keyof QuantizationFormValues)) {
    return leaf as keyof QuantizationFormValues;
  }
  return null;
}

export function QuantizationRecipeForm({
  folderDownloads,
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
  const schema = useMemo(() => createQuantizationFormSchema(t, options), [t, options]);

  const {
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
      engine: selectedEngine,
      optionKey: '',
      gpuArch,
      calibrationDataset: '',
    },
  });

  const watchedOptionKey = watch('optionKey');

  useEffect(() => {
    setValue('sourceModel', selectedSourceModel, { shouldValidate: false });
  }, [selectedSourceModel, setValue]);

  useEffect(() => {
    setValue('engine', selectedEngine, { shouldValidate: false });
  }, [selectedEngine, setValue]);

  useEffect(() => {
    setValue('gpuArch', gpuArch, { shouldValidate: false });
  }, [gpuArch, setValue]);

  useEffect(() => {
    const parsed = parseOptionKey(watchedOptionKey);
    const matchingEnabled = parsed
      ? options.find(
          (opt) => opt.method === parsed.method && opt.format === parsed.format && opt.enabled,
        )
      : undefined;
    if (matchingEnabled) {
      return;
    }
    const firstEnabled = options.find((opt) => opt.enabled);
    const nextKey = firstEnabled ? buildOptionKey(firstEnabled.method, firstEnabled.format) : '';
    setValue('optionKey', nextKey, { shouldValidate: false });
  }, [options, watchedOptionKey, setValue]);

  useEffect(() => {
    for (const item of validationErrors) {
      const target = mapServerFieldName(item.loc);
      if (target) {
        setError(target, { type: 'server', message: item.msg });
      }
    }
  }, [validationErrors, setError]);

  const selectedOption = useMemo(() => {
    const parsed = parseOptionKey(watchedOptionKey);
    if (!parsed) {
      return null;
    }
    return (
      options.find((opt) => opt.method === parsed.method && opt.format === parsed.format) ?? null
    );
  }, [options, watchedOptionKey]);

  const showCalibrationField =
    selectedOption !== null &&
    (selectedOption.calibration === 'optional' || selectedOption.calibration === 'required');

  const onSubmit = handleSubmit(async (values) => {
    const parsed = parseOptionKey(values.optionKey);
    if (!parsed) {
      return;
    }
    const payload: QuantizationCreate = {
      sourceModel: values.sourceModel,
      method: parsed.method,
      format: parsed.format,
      engine: values.engine,
    };
    const trimmedCalibration = values.calibrationDataset.trim();
    if (showCalibrationField && trimmedCalibration.length > 0) {
      payload.calibrationDataset = trimmedCalibration;
    }
    const trimmedGpu = values.gpuArch.trim();
    if (trimmedGpu.length > 0) {
      payload.gpuArch = trimmedGpu;
    }
    await onSubmitRecipe(payload);
  });

  const sourceModelRegister = register('sourceModel', {
    onChange: (event: React.ChangeEvent<HTMLSelectElement>) => {
      onSourceModelChange(event.target.value);
    },
  });
  const engineRegister = register('engine', {
    onChange: (event: React.ChangeEvent<HTMLSelectElement>) => {
      onEngineChange(event.target.value);
    },
  });
  const gpuArchRegister = register('gpuArch', {
    onChange: (event: React.ChangeEvent<HTMLInputElement>) => {
      onGpuArchChange(event.target.value);
    },
  });

  const isBusy = isSubmitting || isJobRunning;

  return (
    <form
      onSubmit={(event) => void onSubmit(event)}
      noValidate
      className="space-y-5 rounded-panel border border-border bg-surface p-5"
    >
      <div>
        <h2 className="text-[15px] font-semibold text-ink">{t.quantization.recipeHeading}</h2>
        <p className="mt-0.5 text-xs text-muted">{t.quantization.recipeSubtitle}</p>
      </div>

      <div>
        <label htmlFor="quant-source-model" className="block text-xs font-medium text-muted">
          {t.quantization.sourceModelLabel}
        </label>
        <select
          id="quant-source-model"
          aria-invalid={errors.sourceModel ? 'true' : undefined}
          className="mt-1.5 w-full rounded-lg border border-border bg-raised px-3 py-2 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          style={{ backgroundColor: '#1e2028', color: '#f4f4f5' }}
          {...sourceModelRegister}
        >
          {folderDownloads.map((download) => (
            <option key={download.id} value={download.modelId}>
              {download.modelId}
            </option>
          ))}
        </select>
        {errors.sourceModel ? (
          <p className="mt-1.5 text-xs text-danger">{errors.sourceModel.message}</p>
        ) : null}
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <label htmlFor="quant-engine" className="block text-xs font-medium text-muted">
            {t.quantization.engineLabel}
          </label>
          <select
            id="quant-engine"
            aria-invalid={errors.engine ? 'true' : undefined}
            className="mt-1.5 w-full rounded-lg border border-border bg-raised px-3 py-2 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            style={{ backgroundColor: '#1e2028', color: '#f4f4f5' }}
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

        <div>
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
            className="mt-1.5 w-full rounded-lg border border-border bg-raised px-3 py-2 font-mono text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            {...gpuArchRegister}
          />
          {errors.gpuArch ? (
            <p className="mt-1.5 text-xs text-danger">{errors.gpuArch.message}</p>
          ) : (
            <p className="mt-1 text-[11px] text-faint">{t.quantization.gpuArchHint}</p>
          )}
        </div>
      </div>

      <fieldset className="space-y-2.5">
        <legend className="text-xs font-medium text-muted">{t.quantization.optionsLegend}</legend>

        {optionsStatus === 'loading' ? (
          <div className="rounded-field border border-border bg-page px-4 py-3 text-xs text-muted">
            {t.quantization.optionsLoading}
          </div>
        ) : null}

        {optionsStatus === 'error' && optionsError ? (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-2 rounded-field border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-3 text-xs text-bannerErrorTitle"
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
              className="inline-flex items-center gap-1 rounded-control border border-borderRaised bg-raised px-2.5 py-1 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <RefreshCw className="h-3 w-3" aria-hidden="true" />
              <span>{t.common.retry}</span>
            </button>
          </div>
        ) : null}

        {optionsStatus === 'ready' && options.length === 0 ? (
          <div className="rounded-field border border-border bg-page px-4 py-3 text-xs text-muted">
            {t.quantization.optionsEmpty}
          </div>
        ) : null}

        {optionsStatus === 'ready' && options.length > 0 ? (
          <div className="space-y-2">
            {options.map((option) => {
              const key = buildOptionKey(option.method, option.format);
              const isSelected = watchedOptionKey === key;
              const isBlocked = !option.enabled;
              return (
                <label
                  key={key}
                  className={`flex cursor-pointer items-start gap-3 rounded-field border p-3 transition-colors focus-within:ring-2 focus-within:ring-accent ${
                    isBlocked
                      ? 'cursor-not-allowed border-border bg-page/60 opacity-75'
                      : isSelected
                        ? 'border-accent bg-page'
                        : 'border-border bg-page hover:border-borderRaised'
                  }`}
                >
                  <input
                    type="radio"
                    value={key}
                    disabled={isBlocked}
                    className="mt-0.5 h-4 w-4 shrink-0 accent-[#38bdf8]"
                    {...register('optionKey')}
                  />
                  <div className="min-w-0 flex-1 space-y-1.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span translate="no" className="font-mono text-xs font-semibold text-ink">
                        {option.method} {option.format}
                      </span>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Badge variant={isBlocked ? 'danger' : 'neutral'}>
                          {isBlocked ? (
                            <>
                              <Lock className="h-3 w-3" aria-hidden="true" />
                              <span>{t.quantization.blockedBadge}</span>
                            </>
                          ) : (
                            <span>{t.quantization.calibrationBadges[option.calibration]}</span>
                          )}
                        </Badge>
                        <span className="font-mono text-[11px] tabular-nums text-muted">
                          {t.quantization.typicalDurationPrefix}{' '}
                          {formatTypicalDuration(option.typicalSeconds, t)}
                        </span>
                      </div>
                    </div>
                    {isBlocked && option.blockedReason ? (
                      <p className="break-words text-xs text-danger">{option.blockedReason}</p>
                    ) : null}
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

      {showCalibrationField ? (
        <div>
          <label htmlFor="quant-calibration" className="block text-xs font-medium text-muted">
            {t.quantization.calibrationLabel}
          </label>
          <input
            id="quant-calibration"
            type="text"
            autoComplete="off"
            spellCheck={false}
            placeholder={t.quantization.calibrationPlaceholder}
            aria-invalid={errors.calibrationDataset ? 'true' : undefined}
            className="mt-1.5 w-full rounded-lg border border-border bg-raised px-3 py-2 font-mono text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            {...register('calibrationDataset')}
          />
          {errors.calibrationDataset ? (
            <p className="mt-1.5 text-xs text-danger">{errors.calibrationDataset.message}</p>
          ) : (
            <p className="mt-1 text-[11px] text-faint">
              {selectedOption?.calibration === 'required'
                ? t.quantization.calibrationRequiredHint
                : t.quantization.calibrationOptionalHint}
            </p>
          )}
        </div>
      ) : null}

      {submitError ? (
        <div
          role="alert"
          aria-live="polite"
          className="space-y-1.5 rounded-field border border-bannerErrorBorder bg-bannerErrorBg p-3.5 text-xs text-bannerErrorTitle"
        >
          <div className="flex items-start gap-2">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <div className="min-w-0 space-y-1">
              <p className="font-medium text-ink">{submitError.message}</p>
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
        className="inline-flex w-full items-center justify-center gap-2 rounded-control bg-accent px-4 py-2.5 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
      >
        <Play className="h-3.5 w-3.5" aria-hidden="true" />
        <span>
          {isSubmitting ? t.quantization.submittingButton : t.quantization.submitButton}
        </span>
      </button>
    </form>
  );
}
