import { AlertCircle, KeyRound, Plus, RefreshCw, Trash2 } from 'lucide-react';
import { type KeyboardEvent, useEffect, useId, useState } from 'react';
import { Badge } from '@/components/ui/badge';
import { ApiError } from '@/lib/http';
import { useT } from '@/lib/i18n';
import {
  mapApiErrorToModelProviderError,
  type ModelProviderActionError,
  type MutationResult,
} from '../hooks/useModelProviders';
import type { ModelProvider, ModelProviderUpdatePayload } from '../schemas';
import { formatModelProviderError } from './error-messages';
import { formatCheckedAtRelative } from './relative-time';

export interface ProviderDetailPaneProps {
  provider: ModelProvider;
  isRefreshing: boolean;
  refreshError?: ModelProviderActionError;
  onUpdate: (providerId: string, payload: ModelProviderUpdatePayload) => Promise<MutationResult>;
  onRefresh: (providerId: string) => Promise<void>;
  onRequestDelete: (provider: ModelProvider) => void;
}

const ASCII_NO_SPACES_RE = /^[\x21-\x7E]+$/;

function SettingRow({
  title,
  description,
  htmlFor,
  children,
}: {
  title: string;
  description: string;
  htmlFor?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-3 px-6 py-4 sm:flex-row sm:items-start sm:justify-between sm:gap-6">
      <div className="min-w-0 flex-1">
        {htmlFor ? (
          <label htmlFor={htmlFor} className="block text-[13.5px] font-medium text-ink">
            {title}
          </label>
        ) : (
          <div className="text-[13.5px] font-medium text-ink">{title}</div>
        )}
        <p className="mt-0.5 text-[12px] leading-relaxed text-muted">{description}</p>
      </div>
      <div className="w-full shrink-0 sm:w-[270px]">{children}</div>
    </div>
  );
}

export function ProviderDetailPane({
  provider,
  isRefreshing,
  refreshError,
  onUpdate,
  onRefresh,
  onRequestDelete,
}: ProviderDetailPaneProps) {
  const t = useT();
  const labelId = useId();
  const baseUrlId = useId();
  const apiKeyId = useId();

  // Display name state
  const [labelDraft, setLabelDraft] = useState(provider.label);
  const [labelError, setLabelError] = useState<string | null>(null);
  const [isSavingLabel, setIsSavingLabel] = useState(false);

  // Base URL state (custom only)
  const [baseUrlDraft, setBaseUrlDraft] = useState(provider.baseUrl);
  const [baseUrlError, setBaseUrlError] = useState<string | null>(null);
  const [confirmBaseUrlWarning, setConfirmBaseUrlWarning] = useState(false);
  const [isSavingBaseUrl, setIsSavingBaseUrl] = useState(false);

  // Custom models state
  const [modelsDraft, setModelsDraft] = useState<string[]>(provider.models);
  const [modelsError, setModelsError] = useState<string | null>(null);
  const [isSavingModels, setIsSavingModels] = useState(false);

  // API key state (never prefilled)
  const [isReplacingSecret, setIsReplacingSecret] = useState(false);
  const [apiKeyDraft, setApiKeyDraft] = useState('');
  const [apiKeyError, setApiKeyError] = useState<string | null>(null);
  const [isSavingKey, setIsSavingKey] = useState(false);

  // Sync local drafts when selected provider or its persisted fields change
  useEffect(() => {
    setLabelDraft(provider.label);
    setLabelError(null);
    setBaseUrlDraft(provider.baseUrl);
    setBaseUrlError(null);
    setConfirmBaseUrlWarning(false);
    setModelsDraft(provider.models);
    setModelsError(null);
    setIsReplacingSecret(false);
    setApiKeyDraft('');
    setApiKeyError(null);
  }, [provider.id, provider.label, provider.baseUrl, provider.models, provider.hasSecret]);

  const statusLabel = t.settings.modelProviders.statuses[provider.status];
  const secretSuffix = provider.hasSecret
    ? t.settings.modelProviders.secretSavedStatusSuffix
    : t.settings.modelProviders.noSecretStatusSuffix;
  const topStatusText = provider.enabled
    ? `${statusLabel} · ${secretSuffix}`
    : `${t.settings.modelProviders.disabledStatus} · ${secretSuffix}`;

  const saveLabel = async () => {
    const trimmed = labelDraft.trim();
    if (trimmed === provider.label) {
      setLabelError(null);
      return;
    }
    if (trimmed.length === 0) {
      setLabelError(t.settings.modelProviders.validation.labelRequired);
      return;
    }
    if (trimmed.length > 100) {
      setLabelError(t.settings.modelProviders.validation.labelMax);
      return;
    }
    setLabelError(null);
    setIsSavingLabel(true);
    const result = await onUpdate(provider.id, { label: trimmed });
    setIsSavingLabel(false);
    if (!result.ok && result.error) {
      setLabelError(formatModelProviderError(mapApiErrorToModelProviderError(result.error), t));
    }
  };

  const handleLabelKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      void saveLabel();
    } else if (event.key === 'Escape') {
      setLabelDraft(provider.label);
      setLabelError(null);
    }
  };

  const baseUrlDirty = baseUrlDraft.trim() !== provider.baseUrl;

  const submitBaseUrl = async () => {
    const trimmed = baseUrlDraft.trim();
    if (trimmed.length === 0) {
      setBaseUrlError(t.settings.modelProviders.validation.baseUrlRequired);
      return;
    }
    if (trimmed === provider.baseUrl) {
      setBaseUrlError(null);
      setConfirmBaseUrlWarning(false);
      return;
    }
    if (provider.hasSecret && !confirmBaseUrlWarning) {
      setBaseUrlError(null);
      setConfirmBaseUrlWarning(true);
      return;
    }

    setBaseUrlError(null);
    setIsSavingBaseUrl(true);
    const result = await onUpdate(provider.id, { baseUrl: trimmed });
    setIsSavingBaseUrl(false);

    if (result.ok) {
      setConfirmBaseUrlWarning(false);
      return;
    }

    if (result.error instanceof ApiError && result.error.code === 'invalid_base_url') {
      setBaseUrlError(t.settings.modelProviders.errors.invalidBaseUrl);
      return;
    }
    if (result.error) {
      setBaseUrlError(
        formatModelProviderError(mapApiErrorToModelProviderError(result.error), t),
      );
    }
  };

  const saveModels = async (nextModels: string[]) => {
    const cleaned = nextModels.map((item) => item.trim()).filter((item) => item.length > 0);
    if (cleaned.length > 50) {
      setModelsError(t.settings.modelProviders.validation.modelsMax);
      return;
    }
    for (const item of cleaned) {
      if (item.length > 200) {
        setModelsError(t.settings.modelProviders.validation.modelIdMax);
        return;
      }
    }
    setModelsError(null);
    if (JSON.stringify(cleaned) === JSON.stringify(provider.models)) {
      setModelsDraft(cleaned);
      return;
    }
    setIsSavingModels(true);
    const result = await onUpdate(provider.id, { models: cleaned });
    setIsSavingModels(false);
    if (!result.ok && result.error) {
      setModelsError(
        formatModelProviderError(mapApiErrorToModelProviderError(result.error), t),
      );
    }
  };

  const saveApiKey = async () => {
    const trimmed = apiKeyDraft.trim();
    if (trimmed.length === 0) {
      setApiKeyError(t.settings.modelProviders.validation.apiKeyAsciiNoSpaces);
      return;
    }
    if (trimmed.length > 500) {
      setApiKeyError(t.settings.modelProviders.validation.apiKeyMax);
      return;
    }
    if (!ASCII_NO_SPACES_RE.test(trimmed)) {
      setApiKeyError(t.settings.modelProviders.validation.apiKeyAsciiNoSpaces);
      return;
    }

    setApiKeyError(null);
    setIsSavingKey(true);
    const result = await onUpdate(provider.id, { apiKey: trimmed });
    setIsSavingKey(false);

    if (result.ok) {
      setApiKeyDraft('');
      setIsReplacingSecret(false);
      return;
    }
    if (result.error) {
      setApiKeyError(formatModelProviderError(mapApiErrorToModelProviderError(result.error), t));
    }
  };

  const lastCheckedText = provider.checkedAt
    ? t.settings.modelProviders.rows.verificationLastChecked.replace(
        '{when}',
        formatCheckedAtRelative(provider.checkedAt, t),
      )
    : t.settings.modelProviders.rows.verificationNeverChecked;

  return (
    <div className="min-w-0 flex-1 divide-y divide-border">
      {/* Top status line */}
      <div className="px-6 py-3.5 text-[12.5px] text-muted" aria-live="polite">
        {topStatusText}
      </div>

      {/* Display name */}
      <SettingRow
        title={t.settings.modelProviders.rows.displayNameTitle}
        description={t.settings.modelProviders.rows.displayNameDescription}
        htmlFor={labelId}
      >
        <div>
          <input
            id={labelId}
            name="providerLabel"
            type="text"
            autoComplete="off"
            value={labelDraft}
            disabled={isSavingLabel}
            onChange={(event) => {
              setLabelDraft(event.target.value);
              if (labelError) {
                setLabelError(null);
              }
            }}
            onBlur={() => void saveLabel()}
            onKeyDown={handleLabelKeyDown}
            className="w-full rounded-control border border-borderRaised bg-page px-3 py-1.5 text-[13px] text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          />
          {labelError ? (
            <p role="alert" className="mt-1.5 text-xs text-danger">
              {labelError}
            </p>
          ) : null}
        </div>
      </SettingRow>

      {/* Connection section */}
      <div className="divide-y divide-border">
        <div className="px-6 pt-5 pb-2">
          <h3 className="text-[14px] font-semibold text-ink">
            {t.settings.modelProviders.sections.connection}
          </h3>
        </div>

        <SettingRow
          title={t.settings.modelProviders.rows.driverTitle}
          description={t.settings.modelProviders.rows.driverDescription}
        >
          <p translate="no" className="py-1.5 text-[13px] font-medium text-ink">
            {t.settings.modelProviders.drivers[provider.driver]}
          </p>
        </SettingRow>

        <SettingRow
          title={t.settings.modelProviders.rows.baseUrlTitle}
          description={
            provider.driver === 'custom'
              ? t.settings.modelProviders.rows.baseUrlCustomDescription
              : t.settings.modelProviders.rows.baseUrlBuiltinDescription
          }
          htmlFor={provider.driver === 'custom' ? baseUrlId : undefined}
        >
          {provider.driver === 'custom' ? (
            <div className="space-y-2">
              <input
                id={baseUrlId}
                name="providerBaseUrl"
                type="url"
                autoComplete="off"
                spellCheck={false}
                value={baseUrlDraft}
                disabled={isSavingBaseUrl}
                onChange={(event) => {
                  setBaseUrlDraft(event.target.value);
                  setConfirmBaseUrlWarning(false);
                  if (baseUrlError) {
                    setBaseUrlError(null);
                  }
                }}
                onKeyDown={(event) => {
                  if (event.key === 'Enter') {
                    event.preventDefault();
                    void submitBaseUrl();
                  }
                }}
                className="w-full rounded-control border border-borderRaised bg-page px-3 py-1.5 font-mono text-[12.5px] text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
              />

              {confirmBaseUrlWarning ? (
                <div className="flex items-start gap-2 rounded-field border border-bannerWarnBorder bg-bannerWarnBg px-3 py-2 text-[12px] text-bannerWarnTitle">
                  <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warn" aria-hidden="true" />
                  <span>{t.settings.modelProviders.form.baseUrlChangeWarning}</span>
                </div>
              ) : null}

              {baseUrlDirty ? (
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={isSavingBaseUrl}
                    onClick={() => void submitBaseUrl()}
                    className="inline-flex h-8 items-center rounded-control bg-accent px-3 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
                  >
                    {confirmBaseUrlWarning
                      ? t.settings.modelProviders.rows.baseUrlConfirmButton
                      : t.settings.modelProviders.rows.baseUrlSaveButton}
                  </button>
                  <button
                    type="button"
                    disabled={isSavingBaseUrl}
                    onClick={() => {
                      setBaseUrlDraft(provider.baseUrl);
                      setConfirmBaseUrlWarning(false);
                      setBaseUrlError(null);
                    }}
                    className="inline-flex h-8 items-center rounded-control border border-borderRaised bg-raised px-3 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
                  >
                    {t.common.cancel}
                  </button>
                </div>
              ) : null}

              {baseUrlError ? (
                <p role="alert" className="text-xs text-danger">
                  {baseUrlError}
                </p>
              ) : null}
            </div>
          ) : (
            <p translate="no" className="break-all py-1.5 font-mono text-[12.5px] text-muted">
              {provider.baseUrl}
            </p>
          )}
        </SettingRow>

        <SettingRow
          title={t.settings.modelProviders.rows.modelsTitle}
          description={t.settings.modelProviders.rows.modelsDescription}
        >
          <div className="space-y-2">
            {modelsDraft.map((modelId, index) => (
              <div key={`${provider.id}-model-${index}`} className="flex items-center gap-2">
                <input
                  type="text"
                  autoComplete="off"
                  spellCheck={false}
                  aria-label={`${t.settings.modelProviders.form.modelIdAriaLabel} ${index + 1}`}
                  placeholder={t.settings.modelProviders.form.modelIdPlaceholder}
                  value={modelId}
                  disabled={isSavingModels}
                  onChange={(event) => {
                    const next = [...modelsDraft];
                    next[index] = event.target.value;
                    setModelsDraft(next);
                  }}
                  onBlur={() => void saveModels(modelsDraft)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter') {
                      event.preventDefault();
                      void saveModels(modelsDraft);
                    }
                  }}
                  className="min-w-0 flex-1 rounded-control border border-borderRaised bg-page px-3 py-1.5 font-mono text-[12.5px] text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
                />
                <button
                  type="button"
                  disabled={isSavingModels}
                  aria-label={`${t.settings.modelProviders.form.removeModelAria} ${index + 1}`}
                  onClick={() => {
                    const next = modelsDraft.filter((_, itemIndex) => itemIndex !== index);
                    setModelsDraft(next);
                    void saveModels(next);
                  }}
                  className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-control border border-borderRaised bg-raised text-muted transition-colors hover:border-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
                >
                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            ))}

            {modelsDraft.length < 50 ? (
              <button
                type="button"
                disabled={isSavingModels}
                onClick={() => setModelsDraft((prev) => [...prev, ''])}
                className="inline-flex h-8 items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{t.settings.modelProviders.form.addModelButton}</span>
              </button>
            ) : null}

            {modelsError ? (
              <p role="alert" className="text-xs text-danger">
                {modelsError}
              </p>
            ) : null}
          </div>
        </SettingRow>
      </div>

      {/* Environment section */}
      <div className="divide-y divide-border">
        <div className="px-6 pt-5 pb-2">
          <h3 className="text-[14px] font-semibold text-ink">
            {t.settings.modelProviders.sections.environment}
          </h3>
        </div>

        <SettingRow
          title={t.settings.modelProviders.rows.apiKeyTitle}
          description={t.settings.modelProviders.rows.apiKeyDescription}
          htmlFor={!provider.hasSecret || isReplacingSecret ? apiKeyId : undefined}
        >
          {provider.hasSecret && !isReplacingSecret ? (
            <div className="flex flex-wrap items-center gap-2.5">
              <Badge variant="info">
                <KeyRound className="h-3 w-3" aria-hidden="true" />
                <span>{t.settings.modelProviders.secretSavedBadge}</span>
              </Badge>
              <button
                type="button"
                onClick={() => {
                  setApiKeyDraft('');
                  setApiKeyError(null);
                  setIsReplacingSecret(true);
                }}
                className="inline-flex h-8 items-center rounded-control border border-borderRaised bg-raised px-3 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                {t.settings.modelProviders.replaceSecretButton}
              </button>
            </div>
          ) : (
            <div className="space-y-2">
              <input
                id={apiKeyId}
                name="providerApiKey"
                type="password"
                autoComplete="off"
                spellCheck={false}
                placeholder={t.settings.modelProviders.form.apiKeyPlaceholder}
                value={apiKeyDraft}
                disabled={isSavingKey}
                onChange={(event) => {
                  setApiKeyDraft(event.target.value);
                  if (apiKeyError) {
                    setApiKeyError(null);
                  }
                }}
                onKeyDown={(event) => {
                  if (event.key === 'Enter') {
                    event.preventDefault();
                    void saveApiKey();
                  }
                }}
                className="w-full rounded-control border border-borderRaised bg-page px-3 py-1.5 font-mono text-[12.5px] text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
              />
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={isSavingKey}
                  onClick={() => void saveApiKey()}
                  className="inline-flex h-8 items-center rounded-control bg-accent px-3 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
                >
                  {isSavingKey
                    ? t.settings.modelProviders.savingSecretButton
                    : t.settings.modelProviders.saveSecretButton}
                </button>
                {provider.hasSecret ? (
                  <button
                    type="button"
                    disabled={isSavingKey}
                    onClick={() => {
                      setApiKeyDraft('');
                      setApiKeyError(null);
                      setIsReplacingSecret(false);
                    }}
                    className="inline-flex h-8 items-center rounded-control border border-borderRaised bg-raised px-3 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
                  >
                    {t.common.cancel}
                  </button>
                ) : null}
              </div>
              {apiKeyError ? (
                <p role="alert" className="text-xs text-danger">
                  {apiKeyError}
                </p>
              ) : null}
            </div>
          )}
        </SettingRow>
      </div>

      {/* Verification row */}
      <SettingRow
        title={t.settings.modelProviders.rows.verificationTitle}
        description={`${statusLabel} · ${lastCheckedText}`}
      >
        <div className="space-y-2">
          <button
            type="button"
            disabled={isRefreshing}
            onClick={() => void onRefresh(provider.id)}
            className="inline-flex h-8 items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${isRefreshing ? 'animate-spin motion-reduce:animate-none' : ''}`}
              aria-hidden="true"
            />
            <span>
              {isRefreshing
                ? t.settings.modelProviders.refreshingButton
                : t.settings.modelProviders.refreshButton}
            </span>
          </button>

          {refreshError ? (
            <p role="alert" className="text-xs text-danger">
              {formatModelProviderError(refreshError, t)}
            </p>
          ) : null}
        </div>
      </SettingRow>

      {/* Danger row */}
      <SettingRow
        title={t.settings.modelProviders.rows.removeTitle}
        description={t.settings.modelProviders.rows.removeDescription}
      >
        <button
          type="button"
          onClick={() => onRequestDelete(provider)}
          className="inline-flex h-8 items-center rounded-control border border-bannerErrorBorder bg-bannerErrorBg px-3 text-xs font-medium text-bannerErrorTitle transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          {t.settings.modelProviders.rows.removeButton}
        </button>
      </SettingRow>
    </div>
  );
}
