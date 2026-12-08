import { useEffect, useState, type FormEvent } from 'react';
import { CheckCircle2, KeyRound, Trash2 } from 'lucide-react';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { useLabQuery } from '@/lib/useLabQuery';
import {
  AI_MODEL_SUGGESTIONS,
  AI_PROVIDERS,
  aiKeyInputSchema,
  aiPreferenceInputSchema,
  deleteAiKey,
  getAiSettings,
  putAiKey,
  putAiPreference,
  type AiProvider,
  type AiSettings,
} from '../aiApi';

interface ProviderCardProps {
  provider: AiProvider;
  isConfigured: boolean;
  onUpdated: (next: AiSettings) => void;
}

function ProviderKeyCard({ provider, isConfigured, onUpdated }: ProviderCardProps) {
  const t = useT();
  const [apiKey, setApiKey] = useState('');
  const [busyAction, setBusyAction] = useState<'save' | 'remove' | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const label = t.settings.ai.providers[provider];
  const inputId = `ai-key-${provider}`;

  const handleSave = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setErrorMessage(null);

    const parsed = aiKeyInputSchema.safeParse({ apiKey });
    if (!parsed.success) {
      setErrorMessage(t.settings.ai.keyValidationError);
      return;
    }

    setBusyAction('save');
    try {
      const next = await putAiKey(provider, parsed.data.apiKey);
      setApiKey('');
      onUpdated(next);
    } catch (error) {
      setErrorMessage(mapDomainErrorMessage(error, t, t.errors.generic));
    } finally {
      setBusyAction(null);
    }
  };

  const handleRemove = async () => {
    setErrorMessage(null);
    setBusyAction('remove');
    try {
      const next = await deleteAiKey(provider);
      onUpdated(next);
    } catch (error) {
      setErrorMessage(mapDomainErrorMessage(error, t, t.errors.generic));
    } finally {
      setBusyAction(null);
    }
  };

  return (
    <div className="rounded-field border border-border bg-elevated p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <KeyRound className="h-4 w-4 text-accent" aria-hidden="true" />
          <h3 className="text-sm font-semibold text-ink">{label}</h3>
        </div>
        <span
          className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
            isConfigured
              ? 'border border-ok/40 bg-ok/10 text-ok'
              : 'border border-borderRaised bg-surface text-muted'
          }`}
        >
          {isConfigured ? t.settings.ai.configuredBadge : t.settings.ai.notConfiguredBadge}
        </span>
      </div>

      <form onSubmit={(e) => void handleSave(e)} className="space-y-2.5" noValidate>
        <div>
          <label htmlFor={inputId} className="block text-xs font-medium text-muted mb-1">
            {t.settings.ai.keyLabel}
          </label>
          <input
            id={inputId}
            name={`apiKey-${provider}`}
            type="password"
            autoComplete="off"
            spellCheck={false}
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            placeholder={t.settings.ai.keyPlaceholder}
            className="w-full rounded-control border border-borderRaised bg-surface px-3 py-2 text-[13px] text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          />
          <p className="mt-1 text-[11.5px] text-muted">{t.settings.ai.keyHint}</p>
        </div>

        {errorMessage ? (
          <p role="alert" className="text-[12.5px] text-danger">
            {errorMessage}
          </p>
        ) : null}

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="submit"
            disabled={busyAction !== null}
            className="rounded-control bg-accent px-3 py-1.5 text-[12.5px] font-semibold text-page transition-colors hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            {busyAction === 'save' ? t.settings.ai.savingKey : t.settings.ai.saveKey}
          </button>

          {isConfigured ? (
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => void handleRemove()}
              className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-surface px-3 py-1.5 text-[12.5px] font-medium text-danger transition-colors hover:border-danger/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              <span>
                {busyAction === 'remove' ? t.settings.ai.removingKey : t.settings.ai.removeKey}
              </span>
            </button>
          ) : null}
        </div>
      </form>
    </div>
  );
}

export function AiSettingsSection() {
  const t = useT();
  const { data, status, errorMessage, refresh } = useLabQuery(
    getAiSettings,
    t.errors.forbidden,
    t.settings.ai.loadError,
  );

  const [settings, setSettings] = useState<AiSettings | null>(null);
  const [provider, setProvider] = useState<AiProvider>('anthropic');
  const [model, setModel] = useState('');
  const [isSavingPref, setIsSavingPref] = useState(false);
  const [prefError, setPrefError] = useState<string | null>(null);
  const [prefSaved, setPrefSaved] = useState(false);

  useEffect(() => {
    if (data) {
      setSettings(data);
      setProvider(data.provider ?? 'anthropic');
      setModel(data.model ?? '');
    }
  }, [data]);

  const handleSettingsUpdated = (next: AiSettings) => {
    setSettings(next);
    if (next.provider !== null) {
      setProvider(next.provider);
    }
    if (next.model !== null) {
      setModel(next.model);
    } else if (next.provider === null) {
      setModel('');
    }
    setPrefSaved(false);
  };

  const handleSavePreference = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setPrefError(null);
    setPrefSaved(false);

    const parsed = aiPreferenceInputSchema.safeParse({ provider, model });
    if (!parsed.success) {
      setPrefError(t.settings.ai.modelValidationError);
      return;
    }

    setIsSavingPref(true);
    try {
      const next = await putAiPreference(parsed.data.provider, parsed.data.model);
      setSettings(next);
      setPrefSaved(true);
    } catch (error) {
      if (error instanceof ApiError && error.validationErrors?.length) {
        setPrefError(t.settings.ai.modelValidationError);
      } else {
        setPrefError(mapDomainErrorMessage(error, t, t.errors.generic));
      }
    } finally {
      setIsSavingPref(false);
    }
  };

  const configuredSet = new Set(settings?.configured ?? []);
  const suggestions = AI_MODEL_SUGGESTIONS[provider];

  return (
    <section
      aria-labelledby="ai-settings-heading"
      className="rounded-panel border border-border bg-surface p-6 space-y-5"
    >
      <header className="space-y-1">
        <h2 id="ai-settings-heading" className="text-base font-semibold text-ink">
          {t.settings.ai.title}
        </h2>
        <p className="text-[13px] text-muted">{t.settings.ai.description}</p>
      </header>

      {status === 'loading' && settings === null ? (
        <p role="status" className="text-[13px] text-muted">
          {t.settings.ai.loading}
        </p>
      ) : status === 'error' && settings === null ? (
        <div role="alert" className="space-y-2 text-[13px] text-danger">
          <p>{errorMessage}</p>
          <button
            type="button"
            onClick={() => void refresh()}
            className="rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {t.common.retry}
          </button>
        </div>
      ) : (
        <div className="space-y-5">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {AI_PROVIDERS.map((p) => (
              <ProviderKeyCard
                key={p}
                provider={p}
                isConfigured={configuredSet.has(p)}
                onUpdated={handleSettingsUpdated}
              />
            ))}
          </div>

          <form
            onSubmit={(e) => void handleSavePreference(e)}
            className="rounded-field border border-border bg-elevated p-4 space-y-4"
            noValidate
          >
            <h3 className="text-sm font-semibold text-ink">{t.settings.ai.preferenceTitle}</h3>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label
                  htmlFor="ai-preference-provider"
                  className="block text-xs font-medium text-muted mb-1"
                >
                  {t.settings.ai.providerLabel}
                </label>
                <select
                  id="ai-preference-provider"
                  name="provider"
                  value={provider}
                  onChange={(e) => {
                    const nextProvider = e.target.value as AiProvider;
                    setProvider(nextProvider);
                    setPrefError(null);
                    setPrefSaved(false);
                  }}
                  className="w-full rounded-control border border-borderRaised bg-surface px-3 py-2 text-[13px] text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  {AI_PROVIDERS.map((p) => (
                    <option key={p} value={p} className="bg-surface text-ink">
                      {t.settings.ai.providers[p]}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label
                  htmlFor="ai-preference-model"
                  className="block text-xs font-medium text-muted mb-1"
                >
                  {t.settings.ai.modelLabel}
                </label>
                <input
                  id="ai-preference-model"
                  name="model"
                  type="text"
                  autoComplete="off"
                  spellCheck={false}
                  value={model}
                  onChange={(e) => {
                    setModel(e.target.value);
                    setPrefError(null);
                    setPrefSaved(false);
                  }}
                  placeholder={t.settings.ai.modelPlaceholder}
                  className="w-full rounded-control border border-borderRaised bg-surface px-3 py-2 font-mono text-[13px] text-ink placeholder:font-sans placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11.5px] text-muted">
                {t.settings.ai.modelSuggestionsLabel}:
              </span>
              {suggestions.map((suggestion) => (
                <button
                  key={suggestion}
                  type="button"
                  onClick={() => {
                    setModel(suggestion);
                    setPrefError(null);
                    setPrefSaved(false);
                  }}
                  className="rounded-full border border-borderRaised bg-surface px-2.5 py-1 font-mono text-[11.5px] text-ink transition-colors hover:border-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  {suggestion}
                </button>
              ))}
            </div>

            {prefError ? (
              <p role="alert" className="text-[12.5px] text-danger">
                {prefError}
              </p>
            ) : null}

            {prefSaved ? (
              <p
                role="status"
                aria-live="polite"
                className="inline-flex items-center gap-1.5 text-[12.5px] text-ok"
              >
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                <span>{t.settings.ai.preferenceSaved}</span>
              </p>
            ) : null}

            <div>
              <button
                type="submit"
                disabled={isSavingPref}
                className="rounded-control bg-accent px-3.5 py-2 text-[13px] font-semibold text-page transition-colors hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
              >
                {isSavingPref ? t.settings.ai.savingPreference : t.settings.ai.savePreference}
              </button>
            </div>
          </form>
        </div>
      )}
    </section>
  );
}
