// Row look ported from LearnHarness components/settings/keys-section.tsx and model-menu.tsx (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import { useEffect, useRef, useState, type FormEvent } from 'react';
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
  getCliAccounts,
  modelLabel,
  putAiKey,
  putAiOcrPreference,
  putAiPreference,
  type AiProvider,
  type AiSettings,
} from '../aiApi';
import { CliAccountRow } from './CliAccountRow';

const OTHER_MODEL = '__other__';

/** The models of the provider as a menu; "Other…" lets the user type any id. */
function ModelPicker({
  id,
  provider,
  value,
  onChange,
}: {
  id: string;
  provider: AiProvider;
  value: string;
  onChange: (next: string) => void;
}) {
  const t = useT();
  const suggestions = AI_MODEL_SUGGESTIONS[provider];
  const [custom, setCustom] = useState(value !== '' && !suggestions.includes(value));
  const firstRender = useRef(true);
  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    // A new provider: keep the model only if it is one of its own.
    setCustom(false);
    if (!suggestions.includes(value)) onChange('');
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [provider]);
  const selected = custom ? OTHER_MODEL : suggestions.includes(value) ? value : '';
  return (
    <div className="flex flex-wrap items-center gap-2">
      <ThinSelect
        id={id}
        value={selected}
        onChange={(next) => {
          if (next === OTHER_MODEL) {
            setCustom(true);
            return;
          }
          setCustom(false);
          onChange(next);
        }}
      >
        <option value="">{t.settings.ai.modelChoose}</option>
        {suggestions.map((m) => (
          <option key={m} value={m}>
            {modelLabel(m)}
          </option>
        ))}
        <option value={OTHER_MODEL}>{t.settings.ai.modelOther}</option>
      </ThinSelect>
      {custom ? (
        <ThinInput
          id={`${id}-custom`}
          name="modelCustom"
          type="text"
          autoComplete="off"
          spellCheck={false}
          aria-label={t.settings.ai.modelLabel}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder={t.settings.ai.modelPlaceholder}
          className="w-64 max-w-full"
        />
      ) : null}
    </div>
  );
}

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
function CliProviderRow({ provider }: { provider: 'claude_code' | 'agy_gemini' | 'bedrock' }) {
  const t = useT();
  return (
    <div data-testid={`key-${provider}`} className="flex flex-col gap-1 rounded-sm px-1 py-1.5">
      <div className="flex items-center justify-between gap-3">
        <span className="font-ui text-xs text-foreground">{t.settings.ai.providers[provider]}</span>
        <span className="font-mono text-[11px] text-muted-foreground">{t.settings.ai.configuredBadge}</span>
      </div>
      <p className="text-[11px] text-muted-foreground/70">
        {provider === 'claude_code' ? t.settings.ai.claudeCodeNote : provider === 'agy_gemini' ? t.settings.ai.agyGeminiNote : t.settings.ai.bedrockNote}
      </p>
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

  // A failed list just hides the CLI rows and their providers from the dropdown.
  const { data: cliAccounts, refresh: refreshCli } = useLabQuery(getCliAccounts, t.errors.forbidden, t.settings.ai.loadError);

  const [settings, setSettings] = useState<AiSettings | null>(null);
  const [provider, setProvider] = useState<AiProvider>('agy_gemini');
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
      setProvider(data.provider ?? 'agy_gemini');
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

    const parsed = aiPreferenceInputSchema.safeParse({ provider: selectedProvider, model });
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
  const cliByProvider = new Map((cliAccounts ?? []).map((a) => [a.provider, a]));
  // Only providers this user can really use: a saved key, bedrock enabled, or a connected CLI account.
  const availableProviders = AI_PROVIDERS.filter((p) => {
    if (!configuredSet.has(p)) return false;
    return p === 'claude_code' || p === 'agy_gemini' ? cliByProvider.get(p)?.connected === true : true;
  });
  const selectedProvider = availableProviders.includes(provider) ? provider : (availableProviders[0] ?? provider);
  const handleCliChanged = () => {
    void refresh();
    void refreshCli();
  };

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
            {(cliAccounts ?? []).map((account) => (
              <CliAccountRow key={account.provider} account={account} onChanged={handleCliChanged} />
            ))}
            {configuredSet.has('bedrock') ? <CliProviderRow provider="bedrock" /> : null}
            <form onSubmit={(e) => void handleSavePreference(e)} className="mt-3 flex flex-col gap-2 border-t border-border/60 pt-3" noValidate>
              <SettingsRow label={t.settings.ai.providerLabel} htmlFor="ai-preference-provider">
                <ThinSelect
                  id="ai-preference-provider"
                  value={selectedProvider}
                  onChange={(value) => {
                    setProvider(value as AiProvider);
                    setPrefError(null);
                    setPrefSaved(false);
                  }}
                >
                  {availableProviders.map((p) => (
                    <option key={p} value={p}>
                      {t.settings.ai.providers[p]}
                    </option>
                  ))}
                </ThinSelect>
              </SettingsRow>
              <SettingsRow label={t.settings.ai.modelLabel} htmlFor="ai-preference-model">
                <ModelPicker
                  id="ai-preference-model"
                  provider={selectedProvider}
                  value={model}
                  onChange={(next) => {
                    setModel(next);
                    setPrefError(null);
                    setPrefSaved(false);
                  }}
                />
              </SettingsRow>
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
                  {availableProviders.map((p) => (
                    <option key={p} value={p}>
                      {t.settings.ai.providers[p]}
                    </option>
                  ))}
                </ThinSelect>
              </SettingsRow>
              {ocrSelection !== 'same_as_tutor' ? (
                <SettingsRow label={t.settings.ai.ocrModelLabel} htmlFor="ai-ocr-model">
                  <ModelPicker
                    id="ai-ocr-model"
                    provider={ocrSelection}
                    value={ocrModel}
                    onChange={(next) => {
                      setOcrModel(next);
                      setOcrError(null);
                      setOcrSaved(false);
                    }}
                  />
                </SettingsRow>
              ) : (
                <p className="px-1 text-xs text-muted-foreground/70">{t.settings.ai.ocrSameAsTutorHint}</p>
              )}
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
