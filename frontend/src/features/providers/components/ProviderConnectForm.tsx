import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, ExternalLink, EyeOff, Lock } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { useForm } from 'react-hook-form';
import { ApiError } from '@/lib/http';
import { useT } from '@/lib/i18n';
import type { TranslationDictionary } from '@/lib/i18n/it';
import { humanizeAuthField } from '../format';
import {
  mapApiErrorToProviderError,
  type ProviderActionError,
} from '../hooks/useCloudProviders';
import { createProviderCredentialsSchema, type ProviderRead } from '../schemas';

export interface ProviderConnectFormProps {
  provider: ProviderRead;
  isReplacing: boolean;
  onSave: (
    providerId: string,
    credentials: Record<string, string>,
  ) => Promise<{ ok: boolean; error?: unknown }>;
  onCancel: () => void;
}

const PROVIDER_LINKS: Record<string, { url: string; display: string }> = {
  runpod: {
    url: 'https://runpod.io/console/user/settings',
    display: 'runpod.io/console/user/settings',
  },
  modal: {
    url: 'https://modal.com/settings/tokens',
    display: 'modal.com/settings/tokens',
  },
};

function getProviderHint(providerId: string, t: TranslationDictionary): string {
  switch (providerId) {
    case 'runpod':
      return t.providers.runpodFormHint;
    case 'vastai':
      return t.providers.vastaiFormHint;
    case 'modal':
      return t.providers.modalFormHint;
    default:
      return t.providers.connectGenericHint;
  }
}

function getProviderErrorBannerText(
  err: ProviderActionError,
  t: TranslationDictionary,
): string {
  switch (err.kind) {
    case 'invalid_provider_credentials':
      return t.providers.errors.invalidCredentialsTitle;
    case 'invalid_credential_fields':
      return t.providers.errors.invalidCredentialFields;
    case 'too_many_attempts':
      if (err.retryAfterSeconds !== undefined) {
        return `${t.providers.errors.tooManyAttemptsPrefix} ${t.providers.errors.retryAfterPrefix} ${err.retryAfterSeconds} ${t.providers.errors.retrySecondsSuffix}.`;
      }
      return t.providers.errors.tooManyAttemptsPrefix;
    case 'credentials_unavailable':
      return t.providers.errors.credentialsUnavailable;
    case 'provider_unavailable':
      return t.providers.errors.providerUnavailable;
    case 'provider_not_found':
      return t.providers.errors.providerNotFound;
    case 'forbidden':
      return t.providers.errors.forbidden;
    case 'csrf_invalid':
      return t.errors.codes.csrf_invalid;
    default:
      return t.providers.errors.genericError;
  }
}

function buildEmptyDefaults(authFields: string[]): Record<string, string> {
  const defaults: Record<string, string> = {};
  for (const field of authFields) {
    defaults[field] = '';
  }
  return defaults;
}

export function ProviderConnectForm({
  provider,
  isReplacing,
  onSave,
  onCancel,
}: ProviderConnectFormProps) {
  const t = useT();
  const [bannerError, setBannerError] = useState<ProviderActionError | null>(null);

  const schema = useMemo(
    () => createProviderCredentialsSchema(provider.authFields, t),
    [provider.authFields, t],
  );

  const defaultValues = useMemo(
    () => buildEmptyDefaults(provider.authFields),
    [provider.authFields],
  );

  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Record<string, string>>({
    resolver: zodResolver(schema),
    defaultValues,
  });

  useEffect(() => {
    setBannerError(null);
    reset(buildEmptyDefaults(provider.authFields));
  }, [provider.id, provider.authFields, reset]);

  const onSubmit = handleSubmit(async (values) => {
    setBannerError(null);
    const result = await onSave(provider.id, values);
    if (result.ok) {
      reset(buildEmptyDefaults(provider.authFields));
      return;
    }

    const err = result.error;
    if (err instanceof ApiError && err.status === 422 && err.validationErrors) {
      let mappedAny = false;
      for (const item of err.validationErrors) {
        const lastSegment = item.loc[item.loc.length - 1];
        if (typeof lastSegment === 'string' && provider.authFields.includes(lastSegment)) {
          setError(lastSegment, { type: 'server', message: item.msg });
          mappedAny = true;
        }
      }
      if (!mappedAny) {
        setBannerError({ kind: 'invalid_credential_fields' });
      }
      return;
    }

    if (err) {
      setBannerError(mapApiErrorToProviderError(err));
    }
  });

  const linkInfo = PROVIDER_LINKS[provider.id];
  const linkPrefix =
    provider.id === 'modal'
      ? t.providers.modalKeyLinkPrefix
      : t.providers.runpodKeyLinkPrefix;
  const credentialsRejected = bannerError?.kind === 'invalid_provider_credentials';

  return (
    <div className="space-y-4">
      <div>
        <h3 className="text-base font-semibold text-ink">
          {isReplacing ? t.providers.replaceKeysTitlePrefix : t.providers.connectTitlePrefix}{' '}
          <span translate="no">{provider.displayName}</span>
        </h3>
        <p className="mt-1 text-[13px] text-muted">{getProviderHint(provider.id, t)}</p>
      </div>

      {bannerError ? (
        <div
          role="alert"
          aria-live="polite"
          className="flex items-start gap-2.5 rounded-field border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-3 text-[13px] text-bannerErrorTitle"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
          <span>{getProviderErrorBannerText(bannerError, t)}</span>
        </div>
      ) : null}

      <form onSubmit={(event) => void onSubmit(event)} noValidate className="space-y-4">
        {provider.authFields.map((field) => {
          const inputId = `provider-${provider.id}-${field}`;
          const errorId = `${inputId}-error`;
          const fieldError = errors[field]?.message;
          const hasError = Boolean(fieldError) || credentialsRejected;
          const labelText = humanizeAuthField(field, t);

          return (
            <div key={field}>
              <label
                htmlFor={inputId}
                className="mb-1.5 block text-[12.5px] font-medium text-muted"
              >
                {labelText}
              </label>
              <div className="relative">
                <input
                  id={inputId}
                  type="password"
                  autoComplete="off"
                  spellCheck={false}
                  aria-invalid={hasError ? 'true' : 'false'}
                  aria-describedby={fieldError ? errorId : undefined}
                  placeholder="••••••••••••••••••••••••"
                  {...register(field, {
                    onChange: () => {
                      if (bannerError) {
                        setBannerError(null);
                      }
                    },
                  })}
                  className={`h-11 w-full rounded-field border bg-page/90 pl-3.5 pr-10 font-mono text-[13px] text-ink placeholder:text-faint transition-colors focus:outline-none focus:ring-2 focus:ring-accent/30 ${
                    hasError
                      ? 'border-danger focus:border-danger'
                      : 'border-border focus:border-accent'
                  }`}
                />
                <EyeOff
                  aria-hidden="true"
                  className={`pointer-events-none absolute right-3.5 top-1/2 h-4 w-4 -translate-y-1/2 ${
                    hasError ? 'text-danger opacity-85' : 'text-faint'
                  }`}
                />
              </div>
              {fieldError ? (
                <p id={errorId} className="mt-1.5 text-xs text-danger">
                  {fieldError}
                </p>
              ) : null}
            </div>
          );
        })}

        <p className="flex items-center gap-1.5 text-xs text-muted">
          <Lock className="h-3.5 w-3.5 shrink-0 text-faint" aria-hidden="true" />
          <span>{t.providers.encryptionNote}</span>
        </p>

        <div className="flex flex-wrap items-center justify-between gap-4 border-t border-white/10 pt-4">
          <div className="flex items-center gap-2.5">
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex h-9 items-center justify-center rounded-control bg-accent px-4 text-[13px] font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
            >
              {isSubmitting ? t.providers.savingButton : t.providers.saveButton}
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

          {linkInfo ? (
            <span className="inline-flex items-center gap-1.5 text-[12.5px] text-muted">
              <span>{linkPrefix}</span>
              <a
                href={linkInfo.url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 font-medium text-accent hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                <span translate="no">{linkInfo.display}</span>
                <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
              </a>
            </span>
          ) : null}
        </div>
      </form>
    </div>
  );
}
