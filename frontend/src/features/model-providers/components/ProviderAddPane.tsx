import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle } from 'lucide-react';
import { useId, useMemo, useState } from 'react';
import { useForm } from 'react-hook-form';
import { ApiError } from '@/lib/http';
import { useT } from '@/lib/i18n';
import {
  mapApiErrorToModelProviderError,
  type MutationResult,
} from '../hooks/useModelProviders';
import {
  createModelProviderFormSchema,
  MODEL_PROVIDER_DRIVERS,
  type ModelProvider,
  type ModelProviderCreatePayload,
  type ModelProviderFormValues,
} from '../schemas';
import { formatModelProviderError } from './error-messages';

export interface ProviderAddPaneProps {
  isEmptyState: boolean;
  canCancel: boolean;
  onCreate: (payload: ModelProviderCreatePayload) => Promise<MutationResult>;
  onCreated: (provider: ModelProvider) => void;
  onCancel: () => void;
}

export function ProviderAddPane({
  isEmptyState,
  canCancel,
  onCreate,
  onCreated,
  onCancel,
}: ProviderAddPaneProps) {
  const t = useT();
  const [formBannerError, setFormBannerError] = useState<string | null>(null);

  const driverId = useId();
  const labelId = useId();
  const baseUrlId = useId();
  const apiKeyId = useId();

  const schema = useMemo(() => createModelProviderFormSchema('create', null, t), [t]);

  const {
    register,
    watch,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<ModelProviderFormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      driver: 'openrouter',
      label: '',
      baseUrl: '',
      apiKey: '',
      enabled: true,
      models: [],
    },
  });

  const selectedDriver = watch('driver');
  const showBaseUrl = selectedDriver === 'custom';

  const onSubmit = handleSubmit(async (values) => {
    setFormBannerError(null);

    const payload: ModelProviderCreatePayload = {
      driver: values.driver,
      label: values.label.trim(),
    };
    if (showBaseUrl) {
      payload.baseUrl = values.baseUrl.trim();
    }
    if (values.apiKey.length > 0) {
      payload.apiKey = values.apiKey;
    }

    const result = await onCreate(payload);
    if (result.ok && result.provider) {
      onCreated(result.provider);
      return;
    }
    if (!result.error) {
      return;
    }

    if (result.error instanceof ApiError) {
      if (result.error.code === 'invalid_base_url') {
        setError('baseUrl', {
          type: 'server',
          message: t.settings.modelProviders.errors.invalidBaseUrl,
        });
        return;
      }
      if (result.error.status === 422 && result.error.validationErrors) {
        let mappedAny = false;
        for (const fieldError of result.error.validationErrors) {
          const fieldName = fieldError.loc[fieldError.loc.length - 1];
          if (
            fieldName === 'driver' ||
            fieldName === 'label' ||
            fieldName === 'baseUrl' ||
            fieldName === 'apiKey'
          ) {
            setError(fieldName, { type: 'server', message: fieldError.msg });
            mappedAny = true;
          }
        }
        if (mappedAny) {
          return;
        }
      }
    }

    setFormBannerError(
      formatModelProviderError(mapApiErrorToModelProviderError(result.error), t),
    );
  });

  return (
    <div className="min-w-0 flex-1 divide-y divide-border">
      {isEmptyState ? (
        <div className="px-6 py-4">
          <h3 className="text-[14px] font-semibold text-ink">
            {t.settings.modelProviders.emptyTitle}
          </h3>
          <p className="mt-1 text-[12.5px] text-muted">
            {t.settings.modelProviders.emptyDescription}
          </p>
        </div>
      ) : (
        <div className="px-6 py-4">
          <h3 className="text-[14px] font-semibold text-ink">
            {t.settings.modelProviders.form.createTitle}
          </h3>
        </div>
      )}

      <form onSubmit={onSubmit} noValidate className="divide-y divide-border">
        {formBannerError ? (
          <div className="px-6 py-3">
            <div
              role="alert"
              aria-live="polite"
              className="flex items-start gap-2.5 rounded-field border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-2.5 text-[12.5px] text-bannerErrorTitle"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
              <span>{formBannerError}</span>
            </div>
          </div>
        ) : null}

        <div className="flex flex-col gap-3 px-6 py-4 sm:flex-row sm:items-start sm:justify-between sm:gap-6">
          <div className="min-w-0 flex-1">
            <label htmlFor={driverId} className="block text-[13.5px] font-medium text-ink">
              {t.settings.modelProviders.form.driverLabel}
            </label>
            <p className="mt-0.5 text-[12px] text-muted">
              {t.settings.modelProviders.rows.driverDescription}
            </p>
          </div>
          <div className="w-full shrink-0 sm:w-[270px]">
            <select
              id={driverId}
              {...register('driver')}
              className="w-full rounded-control border border-borderRaised bg-page px-3 py-1.5 text-[13px] text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {MODEL_PROVIDER_DRIVERS.map((driver) => (
                <option key={driver} value={driver} className="bg-page text-ink">
                  {t.settings.modelProviders.drivers[driver]}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex flex-col gap-3 px-6 py-4 sm:flex-row sm:items-start sm:justify-between sm:gap-6">
          <div className="min-w-0 flex-1">
            <label htmlFor={labelId} className="block text-[13.5px] font-medium text-ink">
              {t.settings.modelProviders.form.labelLabel}
            </label>
            <p className="mt-0.5 text-[12px] text-muted">
              {t.settings.modelProviders.rows.displayNameDescription}
            </p>
          </div>
          <div className="w-full shrink-0 sm:w-[270px]">
            <input
              id={labelId}
              type="text"
              autoComplete="off"
              placeholder={t.settings.modelProviders.form.labelPlaceholder}
              {...register('label')}
              className="w-full rounded-control border border-borderRaised bg-page px-3 py-1.5 text-[13px] text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            />
            {errors.label ? (
              <p role="alert" className="mt-1.5 text-xs text-danger">
                {errors.label.message}
              </p>
            ) : null}
          </div>
        </div>

        {showBaseUrl ? (
          <div className="flex flex-col gap-3 px-6 py-4 sm:flex-row sm:items-start sm:justify-between sm:gap-6">
            <div className="min-w-0 flex-1">
              <label htmlFor={baseUrlId} className="block text-[13.5px] font-medium text-ink">
                {t.settings.modelProviders.form.baseUrlLabel}
              </label>
              <p className="mt-0.5 text-[12px] text-muted">
                {t.settings.modelProviders.rows.baseUrlCustomDescription}
              </p>
            </div>
            <div className="w-full shrink-0 sm:w-[270px]">
              <input
                id={baseUrlId}
                type="url"
                autoComplete="off"
                spellCheck={false}
                placeholder={t.settings.modelProviders.form.baseUrlPlaceholder}
                {...register('baseUrl')}
                className="w-full rounded-control border border-borderRaised bg-page px-3 py-1.5 font-mono text-[12.5px] text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              />
              {errors.baseUrl ? (
                <p role="alert" className="mt-1.5 text-xs text-danger">
                  {errors.baseUrl.message}
                </p>
              ) : null}
            </div>
          </div>
        ) : null}

        <div className="flex flex-col gap-3 px-6 py-4 sm:flex-row sm:items-start sm:justify-between sm:gap-6">
          <div className="min-w-0 flex-1">
            <label htmlFor={apiKeyId} className="block text-[13.5px] font-medium text-ink">
              {t.settings.modelProviders.form.apiKeyLabel}
            </label>
            <p className="mt-0.5 text-[12px] text-muted">
              {t.settings.modelProviders.rows.apiKeyDescription}
            </p>
          </div>
          <div className="w-full shrink-0 sm:w-[270px]">
            <input
              id={apiKeyId}
              type="password"
              autoComplete="off"
              spellCheck={false}
              placeholder={t.settings.modelProviders.form.apiKeyPlaceholder}
              {...register('apiKey')}
              className="w-full rounded-control border border-borderRaised bg-page px-3 py-1.5 font-mono text-[12.5px] text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            />
            {errors.apiKey ? (
              <p role="alert" className="mt-1.5 text-xs text-danger">
                {errors.apiKey.message}
              </p>
            ) : null}
          </div>
        </div>

        <div className="flex items-center justify-end gap-2.5 px-6 py-4">
          {canCancel ? (
            <button
              type="button"
              disabled={isSubmitting}
              onClick={onCancel}
              className="inline-flex h-8 items-center rounded-control border border-borderRaised bg-raised px-3.5 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
            >
              {t.common.cancel}
            </button>
          ) : null}
          <button
            type="submit"
            disabled={isSubmitting}
            className="inline-flex h-8 items-center rounded-control bg-accent px-4 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            {isSubmitting
              ? t.settings.modelProviders.form.creatingButton
              : t.settings.modelProviders.form.createButton}
          </button>
        </div>
      </form>
    </div>
  );
}
