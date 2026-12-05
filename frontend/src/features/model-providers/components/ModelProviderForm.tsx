import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, AlertTriangle, EyeOff, Lock, Plus, Trash2 } from 'lucide-react';
import { useId, useMemo, useState } from 'react';
import { useFieldArray, useForm } from 'react-hook-form';
import { ApiError } from '@/lib/http';
import { useT } from '@/lib/i18n';
import {
  mapApiErrorToModelProviderError,
  type ModelProviderActionError,
  type MutationResult,
} from '../hooks/useModelProviders';
import {
  createModelProviderFormSchema,
  MODEL_PROVIDER_DRIVERS,
  type ModelProvider,
  type ModelProviderCreatePayload,
  type ModelProviderFormValues,
  type ModelProviderUpdatePayload,
} from '../schemas';
import { formatModelProviderError } from './error-messages';

export interface ModelProviderFormProps {
  mode: 'create' | 'edit';
  initialProvider?: ModelProvider;
  onCreate?: (payload: ModelProviderCreatePayload) => Promise<MutationResult>;
  onUpdate?: (
    providerId: string,
    payload: ModelProviderUpdatePayload,
  ) => Promise<MutationResult>;
  onCancel: () => void;
}

export function ModelProviderForm({
  mode,
  initialProvider,
  onCreate,
  onUpdate,
  onCancel,
}: ModelProviderFormProps) {
  const t = useT();
  const baseId = useId();
  const [bannerError, setBannerError] = useState<ModelProviderActionError | null>(null);

  const fixedDriver = mode === 'edit' && initialProvider ? initialProvider.driver : null;
  const schema = useMemo(
    () => createModelProviderFormSchema(mode, fixedDriver, t),
    [mode, fixedDriver, t],
  );

  const {
    register,
    control,
    handleSubmit,
    watch,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<ModelProviderFormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      driver: initialProvider?.driver ?? 'openai',
      label: initialProvider?.label ?? '',
      baseUrl: initialProvider?.driver === 'custom' ? initialProvider.baseUrl : '',
      apiKey: '',
      enabled: initialProvider?.enabled ?? true,
      models: (initialProvider?.models ?? []).map((value) => ({ value })),
    },
  });

  const { fields, append, remove } = useFieldArray({
    control,
    name: 'models',
  });

  const selectedDriver = watch('driver');
  const currentBaseUrl = watch('baseUrl');
  const currentApiKey = watch('apiKey');

  const effectiveDriver = fixedDriver ?? selectedDriver;
  const isCustomDriver = effectiveDriver === 'custom';
  const showBaseUrlChangeWarning =
    mode === 'edit' &&
    initialProvider?.driver === 'custom' &&
    initialProvider.hasSecret &&
    currentBaseUrl.trim() !== initialProvider.baseUrl &&
    currentApiKey.length === 0;

  const handleServerError = (err: unknown) => {
    if (err instanceof ApiError && err.status === 422) {
      if (err.code === 'invalid_base_url') {
        setError('baseUrl', {
          type: 'server',
          message: t.settings.modelProviders.errors.invalidBaseUrl,
        });
        return;
      }
      if (err.validationErrors && err.validationErrors.length > 0) {
        let mappedAny = false;
        for (const item of err.validationErrors) {
          const last = item.loc[item.loc.length - 1];
          if (last === 'label' || last === 'baseUrl' || last === 'apiKey') {
            setError(last, { type: 'server', message: item.msg });
            mappedAny = true;
          }
        }
        if (mappedAny) {
          return;
        }
      }
    }
    setBannerError(mapApiErrorToModelProviderError(err));
  };

  const onSubmit = handleSubmit(async (values) => {
    setBannerError(null);
    const trimmedModels = values.models
      .map((item) => item.value.trim())
      .filter((item) => item.length > 0);

    let result: MutationResult;
    if (mode === 'create' && onCreate) {
      const payload: ModelProviderCreatePayload = {
        driver: values.driver,
        label: values.label.trim(),
      };
      if (values.driver === 'custom') {
        payload.baseUrl = values.baseUrl.trim();
      }
      if (values.apiKey.length > 0) {
        payload.apiKey = values.apiKey;
      }
      if (trimmedModels.length > 0) {
        payload.models = trimmedModels;
      }
      result = await onCreate(payload);
    } else if (mode === 'edit' && initialProvider && onUpdate) {
      const payload: ModelProviderUpdatePayload = {
        label: values.label.trim(),
        enabled: values.enabled,
        models: trimmedModels,
      };
      if (initialProvider.driver === 'custom') {
        payload.baseUrl = values.baseUrl.trim();
      }
      if (values.apiKey.length > 0) {
        payload.apiKey = values.apiKey;
      }
      result = await onUpdate(initialProvider.id, payload);
    } else {
      return;
    }

    if (result.ok) {
      onCancel();
      return;
    }
    if (result.error) {
      handleServerError(result.error);
    }
  });

  const driverId = `${baseId}-driver`;
  const labelId = `${baseId}-label`;
  const labelErrorId = `${baseId}-label-error`;
  const baseUrlId = `${baseId}-base-url`;
  const baseUrlErrorId = `${baseId}-base-url-error`;
  const apiKeyId = `${baseId}-api-key`;
  const apiKeyErrorId = `${baseId}-api-key-error`;
  const apiKeyNoteId = `${baseId}-api-key-note`;
  const enabledId = `${baseId}-enabled`;

  return (
    <form
      onSubmit={(event) => void onSubmit(event)}
      noValidate
      className="mt-5 space-y-4 rounded-field border border-border bg-page p-4"
    >
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-[14px] font-semibold text-ink">
          {mode === 'create'
            ? t.settings.modelProviders.form.createTitle
            : t.settings.modelProviders.form.editTitle}
        </h3>
      </div>

      {bannerError ? (
        <div
          role="alert"
          aria-live="polite"
          className="flex items-start gap-2.5 rounded-field border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-3 text-[13px] text-bannerErrorTitle"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
          <span>{formatModelProviderError(bannerError, t)}</span>
        </div>
      ) : null}

      {mode === 'create' ? (
        <div>
          <label
            htmlFor={driverId}
            className="mb-1.5 block text-[12.5px] font-medium text-muted"
          >
            {t.settings.modelProviders.form.driverLabel}
          </label>
          <select
            id={driverId}
            {...register('driver')}
            className="h-10 w-full rounded-field border border-border bg-surface px-3 text-[13px] text-ink transition-colors focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/30"
          >
            {MODEL_PROVIDER_DRIVERS.map((driver) => (
              <option key={driver} value={driver} className="bg-surface text-ink">
                {t.settings.modelProviders.drivers[driver]}
              </option>
            ))}
          </select>
        </div>
      ) : null}

      <div>
        <label htmlFor={labelId} className="mb-1.5 block text-[12.5px] font-medium text-muted">
          {t.settings.modelProviders.form.labelLabel}
        </label>
        <input
          id={labelId}
          type="text"
          autoComplete="off"
          aria-invalid={errors.label ? 'true' : 'false'}
          aria-describedby={errors.label ? labelErrorId : undefined}
          placeholder={t.settings.modelProviders.form.labelPlaceholder}
          {...register('label')}
          className={`h-10 w-full rounded-field border bg-surface px-3 text-[13px] text-ink placeholder:text-faint transition-colors focus:outline-none focus:ring-2 focus:ring-accent/30 ${
            errors.label
              ? 'border-danger focus:border-danger'
              : 'border-border focus:border-accent'
          }`}
        />
        {errors.label?.message ? (
          <p id={labelErrorId} className="mt-1.5 text-xs text-danger">
            {errors.label.message}
          </p>
        ) : null}
      </div>

      {isCustomDriver ? (
        <div>
          <label
            htmlFor={baseUrlId}
            className="mb-1.5 block text-[12.5px] font-medium text-muted"
          >
            {t.settings.modelProviders.form.baseUrlLabel}
          </label>
          <input
            id={baseUrlId}
            type="url"
            autoComplete="off"
            spellCheck={false}
            aria-invalid={errors.baseUrl ? 'true' : 'false'}
            aria-describedby={errors.baseUrl ? baseUrlErrorId : undefined}
            placeholder={t.settings.modelProviders.form.baseUrlPlaceholder}
            {...register('baseUrl')}
            className={`h-10 w-full rounded-field border bg-surface px-3 font-mono text-[13px] text-ink placeholder:text-faint transition-colors focus:outline-none focus:ring-2 focus:ring-accent/30 ${
              errors.baseUrl
                ? 'border-danger focus:border-danger'
                : 'border-border focus:border-accent'
            }`}
          />
          {errors.baseUrl?.message ? (
            <p id={baseUrlErrorId} className="mt-1.5 text-xs text-danger">
              {errors.baseUrl.message}
            </p>
          ) : null}

          {showBaseUrlChangeWarning ? (
            <div
              role="status"
              className="mt-2 flex items-start gap-2 rounded-field border border-bannerWarnBorder bg-bannerWarnBg px-3 py-2.5 text-[12px] text-bannerWarnTitle"
            >
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warn" aria-hidden="true" />
              <span>{t.settings.modelProviders.form.baseUrlChangeWarning}</span>
            </div>
          ) : null}
        </div>
      ) : null}

      <div>
        <label htmlFor={apiKeyId} className="mb-1.5 block text-[12.5px] font-medium text-muted">
          {t.settings.modelProviders.form.apiKeyLabel}
        </label>
        <div className="relative">
          <input
            id={apiKeyId}
            type="password"
            autoComplete="off"
            spellCheck={false}
            aria-invalid={errors.apiKey ? 'true' : 'false'}
            aria-describedby={
              errors.apiKey ? `${apiKeyErrorId} ${apiKeyNoteId}` : apiKeyNoteId
            }
            placeholder={t.settings.modelProviders.form.apiKeyPlaceholder}
            {...register('apiKey')}
            className={`h-10 w-full rounded-field border bg-surface pl-3 pr-9 font-mono text-[13px] text-ink placeholder:text-faint transition-colors focus:outline-none focus:ring-2 focus:ring-accent/30 ${
              errors.apiKey
                ? 'border-danger focus:border-danger'
                : 'border-border focus:border-accent'
            }`}
          />
          <EyeOff
            aria-hidden="true"
            className={`pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 ${
              errors.apiKey ? 'text-danger opacity-85' : 'text-faint'
            }`}
          />
        </div>
        {errors.apiKey?.message ? (
          <p id={apiKeyErrorId} className="mt-1.5 text-xs text-danger">
            {errors.apiKey.message}
          </p>
        ) : null}
        <p
          id={apiKeyNoteId}
          className="mt-2 flex items-start gap-1.5 text-[12px] leading-relaxed text-muted"
        >
          <Lock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-faint" aria-hidden="true" />
          <span>
            {mode === 'edit' && initialProvider?.hasSecret
              ? `${t.settings.modelProviders.form.apiKeyEditHint} ${t.settings.modelProviders.form.apiKeyNotValidatedNote}`
              : t.settings.modelProviders.form.apiKeyNotValidatedNote}
          </span>
        </p>
      </div>

      {mode === 'edit' ? (
        <div className="flex items-center gap-2.5">
          <input
            id={enabledId}
            type="checkbox"
            {...register('enabled')}
            className="h-4 w-4 rounded border-border bg-surface text-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          />
          <label htmlFor={enabledId} className="text-[13px] font-medium text-ink">
            {t.settings.modelProviders.form.enabledFieldLabel}
          </label>
        </div>
      ) : null}

      <div className="space-y-2">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[12.5px] font-medium text-muted">
            {t.settings.modelProviders.form.modelsSectionLabel}
          </span>
          <button
            type="button"
            disabled={fields.length >= 50}
            onClick={() => append({ value: '' })}
            className="inline-flex items-center gap-1 rounded-control border border-borderRaised bg-raised px-2.5 py-1 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.settings.modelProviders.form.addModelButton}</span>
          </button>
        </div>

        {fields.map((field, index) => {
          const itemError = errors.models?.[index]?.value?.message;
          const itemInputId = `${baseId}-model-${index}`;
          return (
            <div key={field.id} className="space-y-1">
              <div className="flex items-center gap-2">
                <input
                  id={itemInputId}
                  type="text"
                  autoComplete="off"
                  spellCheck={false}
                  aria-label={t.settings.modelProviders.form.modelIdAriaLabel}
                  aria-invalid={itemError ? 'true' : 'false'}
                  placeholder={t.settings.modelProviders.form.modelIdPlaceholder}
                  {...register(`models.${index}.value`)}
                  className={`h-9 flex-1 rounded-field border bg-surface px-3 font-mono text-xs text-ink placeholder:text-faint transition-colors focus:outline-none focus:ring-2 focus:ring-accent/30 ${
                    itemError
                      ? 'border-danger focus:border-danger'
                      : 'border-border focus:border-accent'
                  }`}
                />
                <button
                  type="button"
                  aria-label={t.settings.modelProviders.form.removeModelAria}
                  onClick={() => remove(index)}
                  className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-control border border-borderRaised bg-raised text-muted transition-colors hover:border-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
              {itemError ? <p className="text-xs text-danger">{itemError}</p> : null}
            </div>
          );
        })}
      </div>

      <div className="flex items-center gap-2.5 border-t border-border pt-4">
        <button
          type="submit"
          disabled={isSubmitting}
          className="inline-flex h-9 items-center justify-center rounded-control bg-accent px-4 text-[13px] font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
        >
          {isSubmitting
            ? mode === 'create'
              ? t.settings.modelProviders.form.creatingButton
              : t.settings.modelProviders.form.savingButton
            : mode === 'create'
              ? t.settings.modelProviders.form.createButton
              : t.settings.modelProviders.form.saveButton}
        </button>
        <button
          type="button"
          disabled={isSubmitting}
          onClick={onCancel}
          className="inline-flex h-9 items-center justify-center rounded-control border border-borderRaised bg-raised px-4 text-[13px] font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
        >
          {t.common.cancel}
        </button>
      </div>
    </form>
  );
}
