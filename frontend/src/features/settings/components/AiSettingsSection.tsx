// Row look ported from LearnHarness components/settings/keys-section.tsx and model-menu.tsx (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import { useEffect, useState, type FormEvent } from 'react';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { useLabQuery } from '@/lib/useLabQuery';
import { LinkButton, SettingsGroup, SettingsRow, SettingsSection, ThinInput, ThinSelect } from '@/components/ui/settings-controls';
import {
  AI_KEY_PROVIDERS,
  AI_MODEL_SUGGESTIONS,
  AI_PROVIDERS,
  aiKeyInputSchema,
  aiPreferenceInputSchema,
  deleteAiKey,
  getAiSettings,
  putAiKey,
  putAiOcrPreference,
  putAiPreference,
  type AiProvider,
  type AiSettings,
} from '../aiApi';

interface ProviderCardProps {
  provider: AiProvider;
  isConfigured: boolean;
  onUpdated: (next: AiSettings) => void;
}

/** One key-value row of the keys table: provider left, status right, paste field beneath. */
function ProviderKeyRow({ provider, isConfigured, onUpdated }: ProviderCardProps) {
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
    <form
      onSubmit={(e) => void handleSave(e)}
      noValidate
      data-testid={`key-${provider}`}
      className="flex flex-col gap-1 rounded-sm px-1 py-1.5"
    >
      <div className="flex items-center gap-2">
        <label htmlFor={inputId} className="shrink-0 font-ui text-xs text-foreground">
          {label}
          <span className="sr-only"> · {t.settings.ai.keyLabel}</span>
        </label>
        <ThinInput
          id={inputId}
          name={`apiKey-${provider}`}
          type="password"
          autoComplete="off"
          spellCheck={false}
          value={apiKey}
          onChange={(e) => setApiKey(e.target.value)}
          placeholder={t.settings.ai.keyPlaceholder}
          className="flex-1"
        />
        <LinkButton type="submit" disabled={busyAction !== null}>
          {busyAction === 'save' ? t.settings.ai.savingKey : t.settings.ai.saveKey}
        </LinkButton>
        {isConfigured ? (
          <LinkButton tone="danger" disabled={busyAction !== null} onClick={() => void handleRemove()}>
            {busyAction === 'remove' ? t.settings.ai.removingKey : t.settings.ai.removeKey}
          </LinkButton>
        ) : null}
        <span className="shrink-0 font-mono text-[11px] text-muted-foreground">
          {isConfigured ? t.settings.ai.configuredBadge : t.settings.ai.notConfiguredBadge}
        </span>
      </div>
      <p className="px-0 text-[11px] text-muted-foreground/70">{t.settings.ai.keyHint}</p>
      {errorMessage ? (
        <p role="alert" className="text-xs text-error">
          {errorMessage}
        </p>
      ) : null}
    </form>
  );
}

/** The CLI providers have no key: shown only when configured. */
function CliProviderRow({ provider }: { provider: 'claude_code' | 'agy_gemini' }) {
  const t = useT();
  return (
    <div data-testid={`key-${provider}`} className="flex flex-col gap-1 rounded-sm px-1 py-1.5">
      <div className="flex items-center justify-between gap-3">
        <span className="font-ui text-xs text-foreground">{t.settings.ai.providers[provider]}</span>
        <span className="font-mono text-[11px] text-muted-foreground">{t.settings.ai.configuredBadge}</span>
      </div>
      <p className="text-[11px] text-muted-foreground/70">
        {provider === 'claude_code' ? t.settings.ai.claudeCodeNote : t.settings.ai.agyGeminiNote}
      </p>
    </div>
  );
}

/** Model suggestions in the model menu's list look (name left, provider id right). */
function SuggestionList({
  suggestions,
  provider,
  onPick,
}: {
  suggestions: readonly string[];
  provider: AiProvider;
  onPick: (model: string) => void;
}) {
  const t = useT();
  if (suggestions.length === 0) return null;
  return (
    <div className="rounded-lg border bg-card p-1">
      <p className="px-2 pb-1 pt-1.5 text-xs uppercase tracking-widest text-muted-foreground">
        {t.settings.ai.modelSuggestionsLabel}
      </p>
      <ul className="flex flex-col">
        {suggestions.map((suggestion) => (
          <li key={suggestion}>
            <button
              type="button"
              onClick={() => onPick(suggestion)}
              className="flex w-full items-center justify-between gap-3 rounded-lg px-2 py-1.5 text-left text-xs transition-colors hover:bg-muted"
            >
              <span className="truncate font-mono text-card-foreground">{suggestion}</span>
              <span className="shrink-0 text-muted-foreground">{t.settings.ai.providers[provider]}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

function SaveLine({
  busy,
  label,
  busyLabel,
  error,
  saved,
}: {
  busy: boolean;
  label: string;
  busyLabel: string;
  error: string | null;
  saved: string | null;
}) {
  return (
    <div className="flex flex-col gap-1 px-1">
      {error ? (
        <p role="alert" className="text-xs text-error">
          {error}
        </p>
      ) : null}
      {saved ? (
        <p role="status" aria-live="polite" className="text-xs text-success">
          {saved}
        </p>
      ) : null}
      <div>
        <LinkButton type="submit" disabled={busy}>
          {busy ? busyLabel : label}
        </LinkButton>
      </div>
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

  const [ocrSelection, setOcrSelection] = useState<AiProvider | 'same_as_tutor'>('same_as_tutor');
  const [ocrModel, setOcrModel] = useState('');
  const [isSavingOcr, setIsSavingOcr] = useState(false);
  const [ocrError, setOcrError] = useState<string | null>(null);
  const [ocrSaved, setOcrSaved] = useState(false);

  useEffect(() => {
    if (data) {
      setSettings(data);
      setProvider(data.provider ?? 'anthropic');
      setModel(data.model ?? '');
      setOcrSelection(data.ocrProvider ?? 'same_as_tutor');
      setOcrModel(data.ocrModel ?? '');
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
    setOcrSelection(next.ocrProvider ?? 'same_as_tutor');
    setOcrModel(next.ocrModel ?? '');
    setPrefSaved(false);
    setOcrSaved(false);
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

  const handleSaveOcr = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setOcrError(null);
    setOcrSaved(false);

    const targetProvider = ocrSelection === 'same_as_tutor' ? settings?.provider ?? null : ocrSelection;
    const targetModel = ocrSelection === 'same_as_tutor' ? settings?.model ?? '' : ocrModel;

    if (ocrSelection === 'same_as_tutor' && (!targetProvider || !targetModel)) {
      setOcrError(t.settings.ai.ocrRequiresTutorPref);
      return;
    }

    const parsed = aiPreferenceInputSchema.safeParse({
      provider: targetProvider,
      model: targetModel,
    });
    if (!parsed.success) {
      setOcrError(t.settings.ai.modelValidationError);
      return;
    }

    setIsSavingOcr(true);
    try {
      const next = await putAiOcrPreference(parsed.data.provider, parsed.data.model);
      setSettings(next);
      setOcrSelection(next.ocrProvider ?? 'same_as_tutor');
      setOcrModel(next.ocrModel ?? '');
      setOcrSaved(true);
    } catch (error) {
      if (error instanceof ApiError && error.validationErrors?.length) {
        setOcrError(t.settings.ai.modelValidationError);
      } else {
        setOcrError(mapDomainErrorMessage(error, t, t.errors.generic));
      }
    } finally {
      setIsSavingOcr(false);
    }
  };

  const configuredSet = new Set(settings?.configured ?? []);
  const suggestions = AI_MODEL_SUGGESTIONS[provider];
  const ocrSuggestions = ocrSelection === 'same_as_tutor' ? [] : AI_MODEL_SUGGESTIONS[ocrSelection];

  return (
    <SettingsSection id="ai-settings-heading" title={t.settings.ai.title} hint={t.settings.ai.description} testid="section-keys">
      {status === 'loading' && settings === null ? (
        <p role="status" className="text-xs text-muted-foreground/70">
          {t.settings.ai.loading}
        </p>
      ) : status === 'error' && settings === null ? (
        <div role="alert" className="flex flex-col gap-2 text-xs text-error">
          <p>{errorMessage}</p>
          <div>
            <LinkButton onClick={() => void refresh()}>{t.common.retry}</LinkButton>
          </div>
        </div>
      ) : (
        <>
          <SettingsGroup label={t.settings.ai.keysGroup} testid="group-provider-keys">
            {AI_KEY_PROVIDERS.map((p) => (
              <ProviderKeyRow
                key={p}
                provider={p}
                isConfigured={configuredSet.has(p)}
                onUpdated={handleSettingsUpdated}
              />
            ))}
            {configuredSet.has('claude_code') ? <CliProviderRow provider="claude_code" /> : null}
            {configuredSet.has('agy_gemini') ? <CliProviderRow provider="agy_gemini" /> : null}
          </SettingsGroup>

          <SettingsGroup label={t.settings.ai.preferenceTitle} testid="group-model">
            <form onSubmit={(e) => void handleSavePreference(e)} className="flex flex-col gap-2" noValidate>
              <SettingsRow label={t.settings.ai.providerLabel} htmlFor="ai-preference-provider">
                <ThinSelect
                  id="ai-preference-provider"
                  value={provider}
                  onChange={(value) => {
                    setProvider(value as AiProvider);
                    setPrefError(null);
                    setPrefSaved(false);
                  }}
                >
                  {AI_PROVIDERS.map((p) => (
                    <option key={p} value={p}>
                      {t.settings.ai.providers[p]}
                    </option>
                  ))}
                </ThinSelect>
              </SettingsRow>
              <SettingsRow label={t.settings.ai.modelLabel} htmlFor="ai-preference-model">
                <ThinInput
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
                  className="w-72 max-w-full"
                />
              </SettingsRow>
              <SuggestionList
                suggestions={suggestions}
                provider={provider}
                onPick={(suggestion) => {
                  setModel(suggestion);
                  setPrefError(null);
                  setPrefSaved(false);
                }}
              />
              <SaveLine
                busy={isSavingPref}
                label={t.settings.ai.savePreference}
                busyLabel={t.settings.ai.savingPreference}
                error={prefError}
                saved={prefSaved ? t.settings.ai.preferenceSaved : null}
              />
            </form>
          </SettingsGroup>

          <SettingsGroup label={t.settings.ai.ocrTitle} testid="group-ocr">
            <form onSubmit={(e) => void handleSaveOcr(e)} className="flex flex-col gap-2" noValidate>
              <p className="px-1 text-xs text-muted-foreground">{t.settings.ai.ocrDescription}</p>
              <SettingsRow label={t.settings.ai.ocrProviderLabel} htmlFor="ai-ocr-provider">
                <ThinSelect
                  id="ai-ocr-provider"
                  value={ocrSelection}
                  onChange={(value) => {
                    setOcrSelection(value as AiProvider | 'same_as_tutor');
                    setOcrError(null);
                    setOcrSaved(false);
                  }}
                >
                  <option value="same_as_tutor">{t.settings.ai.ocrSameAsTutor}</option>
                  {AI_PROVIDERS.filter((p) => p !== 'agy_gemini').map((p) => (
                    <option key={p} value={p}>
                      {t.settings.ai.providers[p]}
                    </option>
                  ))}
                </ThinSelect>
              </SettingsRow>
              {ocrSelection !== 'same_as_tutor' ? (
                <SettingsRow label={t.settings.ai.ocrModelLabel} htmlFor="ai-ocr-model">
                  <ThinInput
                    id="ai-ocr-model"
                    name="ocrModel"
                    type="text"
                    autoComplete="off"
                    spellCheck={false}
                    value={ocrModel}
                    onChange={(e) => {
                      setOcrModel(e.target.value);
                      setOcrError(null);
                      setOcrSaved(false);
                    }}
                    placeholder={t.settings.ai.modelPlaceholder}
                    className="w-72 max-w-full"
                  />
                </SettingsRow>
              ) : (
                <p className="px-1 text-xs text-muted-foreground/70">{t.settings.ai.ocrSameAsTutorHint}</p>
              )}
              {ocrSelection !== 'same_as_tutor' ? (
                <SuggestionList
                  suggestions={ocrSuggestions}
                  provider={ocrSelection}
                  onPick={(suggestion) => {
                    setOcrModel(suggestion);
                    setOcrError(null);
                    setOcrSaved(false);
                  }}
                />
              ) : null}
              <SaveLine
                busy={isSavingOcr}
                label={t.settings.ai.ocrSave}
                busyLabel={t.settings.ai.ocrSaving}
                error={ocrError}
                saved={ocrSaved ? t.settings.ai.ocrSaved : null}
              />
            </form>
          </SettingsGroup>
        </>
      )}
    </SettingsSection>
  );
}
