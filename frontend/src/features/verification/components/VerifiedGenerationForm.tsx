import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, Cpu, Play, RefreshCw } from 'lucide-react';
import { useEffect, useMemo } from 'react';
import { useController, useForm } from 'react-hook-form';
import { Link } from 'react-router-dom';
import { GLASS_INSET_CLASS, GLASS_PANEL_CLASS, GlassPanel } from '@/components/ui/GlassPanel';
import { buildModelFilePath, type ModelDownloadRead } from '@/features/downloads/schemas';
import {
  engineTakesFile,
  engineTakesFolder,
  isSelfServedEngine,
  isServerDefinedEngine,
} from '@/features/engines/format';
import type { RegisteredEngine } from '@/features/engines/schemas';
import type { Machine } from '@/features/machines/schemas';
import type { ValidationErrorItem } from '@/lib/http';
import { useLanguage, useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import type { VerificationDomainError } from '../hooks/useSandboxStatus';
import type { SetupLoadStatus } from '../hooks/useVerificationSetup';
import { getVerificationCopy } from '../i18n';
import {
  createVerifiedGenerationFormSchema,
  orderGates,
  type VerificationGate,
  verificationLanguageSchema,
  type VerifiedGenerationCreate,
  type VerifiedGenerationFormValues,
} from '../schemas';
import { GateControlsSection } from './GateControlsSection';

export interface VerifiedGenerationFormProps {
  loadStatus: SetupLoadStatus;
  loadError: string | null;
  onReloadSetup: () => Promise<void>;
  machines: Machine[];
  machinesAvailable: boolean;
  selectedMachineId: string;
  onMachineChange: (machineId: string) => void;
  engines: RegisteredEngine[];
  downloads: ModelDownloadRead[];
  sandboxGatesAllowed: boolean;
  isSubmitting: boolean;
  isJobRunning: boolean;
  submitError: VerificationDomainError | null;
  validationErrors: ValidationErrorItem[];
  onSubmitGeneration: (payload: VerifiedGenerationCreate) => Promise<void>;
}

const KNOWN_FIELDS: readonly (keyof VerifiedGenerationFormValues)[] = [
  'machineId',
  'engine',
  'modelFile',
  'modelName',
  'prompt',
  'promptFormat',
  'maxTokens',
  'context',
  'language',
  'gates',
  'timeoutSeconds',
  'maxAttempts',
  'temperatureStart',
  'temperatureStep',
];

function mapServerField(loc: Array<string | number>): keyof VerifiedGenerationFormValues | null {
  const leaf = String(loc[loc.length - 1] ?? '');
  return KNOWN_FIELDS.find((field) => field === leaf) ?? null;
}

function pickDefaultEngine(engines: RegisteredEngine[]): string {
  const installed = engines.find((engine) => engine.installed);
  return installed?.name ?? engines[0]?.name ?? '';
}

export function VerifiedGenerationForm({
  loadStatus,
  loadError,
  onReloadSetup,
  machines,
  machinesAvailable,
  selectedMachineId,
  onMachineChange,
  engines,
  downloads,
  sandboxGatesAllowed,
  isSubmitting,
  isJobRunning,
  submitError,
  validationErrors,
  onSubmitGeneration,
}: VerifiedGenerationFormProps) {
  const { language } = useLanguage();
  const t = useT();
  const copy = useMemo(() => getVerificationCopy(language), [language]);
  const schema = useMemo(() => createVerifiedGenerationFormSchema(copy), [copy]);

  const defaultEngineName = useMemo(() => pickDefaultEngine(engines), [engines]);

  const {
    control,
    register,
    handleSubmit,
    watch,
    getValues,
    setValue,
    setError,
    formState: { errors },
  } = useForm<VerifiedGenerationFormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      machineId: selectedMachineId,
      engine: defaultEngineName,
      modelFile: '',
      modelName: '',
      prompt: '',
      promptFormat: 'chat',
      maxTokens: 512,
      context: 4096,
      language: 'python',
      gates: ['syntax'],
      timeoutSeconds: 60,
      maxAttempts: 3,
      temperatureStart: 0.2,
      temperatureStep: 0.2,
    },
  });

  const { field: gatesField } = useController({ name: 'gates', control });
  const watchedEngine = watch('engine');
  const watchedLanguage = watch('language');

  const selectedEngine = useMemo(
    () => engines.find((item) => item.name === watchedEngine) ?? null,
    [engines, watchedEngine],
  );
  const isServerEngine = isServerDefinedEngine(selectedEngine);
  const isSelfServed = isSelfServedEngine(selectedEngine);

  const engineDownloads = useMemo(() => {
    if (!selectedEngine || isServerEngine || isSelfServed) {
      return [];
    }
    return downloads.filter((download) =>
      download.kind === 'folder'
        ? engineTakesFolder(selectedEngine)
        : engineTakesFile(selectedEngine),
    );
  }, [downloads, selectedEngine, isServerEngine, isSelfServed]);

  useEffect(() => {
    setValue('machineId', selectedMachineId, { shouldValidate: false });
  }, [selectedMachineId, setValue]);

  useEffect(() => {
    const current = getValues('engine');
    if ((!current || !engines.some((e) => e.name === current)) && defaultEngineName) {
      setValue('engine', defaultEngineName, { shouldValidate: false });
    }
  }, [engines, defaultEngineName, getValues, setValue]);

  useEffect(() => {
    if (isServerEngine || isSelfServed) {
      setValue('modelFile', '', { shouldValidate: false });
      return;
    }
    const currentFile = getValues('modelFile');
    const paths = engineDownloads.map((item) => buildModelFilePath(item));
    if (!paths.includes(currentFile)) {
      setValue('modelFile', paths[0] ?? '', { shouldValidate: false });
    }
  }, [engineDownloads, isServerEngine, isSelfServed, getValues, setValue]);

  useEffect(() => {
    const allowed = gatesField.value.filter((gate) =>
      gate === 'syntax' ? true : sandboxGatesAllowed && watchedLanguage === 'python',
    );
    if (allowed.length !== gatesField.value.length) {
      gatesField.onChange(allowed.length > 0 ? allowed : ['syntax']);
    }
  }, [sandboxGatesAllowed, watchedLanguage, gatesField]);

  useEffect(() => {
    for (const item of validationErrors) {
      const target = mapServerField(item.loc);
      if (target) {
        setError(target, { type: 'server', message: item.msg });
      }
    }
  }, [validationErrors, setError]);

  if (loadStatus === 'loading') {
    return <GlassPanel className="text-xs text-muted">{copy.generateForm.loadingSetup}</GlassPanel>;
  }

  if (loadStatus === 'error') {
    return (
      <div
        role="alert"
        className="flex flex-wrap items-center justify-between gap-3 rounded-[28px] border border-bannerErrorBorder bg-bannerErrorBg p-6 text-xs text-bannerErrorTitle"
      >
        <div className="flex items-center gap-2">
          <AlertCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
          <span>{loadError ?? copy.generateForm.loadSetupError}</span>
        </div>
        <button
          type="button"
          onClick={() => void onReloadSetup()}
          className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{t.common.retry}</span>
        </button>
      </div>
    );
  }

  if (engines.length === 0) {
    return (
      <GlassPanel className="space-y-3">
        <div className="flex items-start gap-2.5">
          <Cpu className="mt-0.5 h-5 w-5 shrink-0 text-accent" aria-hidden="true" />
          <div className="space-y-1">
            <h2 className="text-[17px] font-semibold tracking-tight text-ink">
              {copy.generateForm.noEnginesTitle}
            </h2>
            <p className="text-xs text-muted">{copy.generateForm.noEnginesDescription}</p>
          </div>
        </div>
        <Link
          to="/machines"
          className="inline-flex items-center rounded-full bg-accent px-4 py-2 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          {copy.generateForm.goToMachines}
        </Link>
      </GlassPanel>
    );
  }

  const handleToggleGate = (gate: VerificationGate) => {
    const current = gatesField.value;
    const exists = current.includes(gate);
    const next = exists ? current.filter((item) => item !== gate) : [...current, gate];
    gatesField.onChange(orderGates(next));
  };

  const machineRegister = register('machineId', {
    onChange: (event: React.ChangeEvent<HTMLSelectElement>) => {
      onMachineChange(event.target.value);
    },
  });

  const languageRegister = register('language', {
    onChange: (event: React.ChangeEvent<HTMLSelectElement>) => {
      const parsed = verificationLanguageSchema.safeParse(event.target.value);
      if (parsed.success && parsed.data === 'json') {
        gatesField.onChange(['syntax']);
      }
    },
  });

  const missingLocalModel = !isServerEngine && !isSelfServed && engineDownloads.length === 0;

  const onSubmit = handleSubmit(async (values) => {
    const allowedGates = orderGates(
      values.gates.filter((gate) =>
        gate === 'syntax' ? true : sandboxGatesAllowed && values.language === 'python',
      ),
    );

    const payload: VerifiedGenerationCreate = {
      engine: values.engine,
      prompt: values.prompt,
      maxTokens: values.maxTokens,
      context: values.context,
      promptFormat: values.promptFormat,
      language: values.language,
      gates: allowedGates,
      maxAttempts: values.maxAttempts,
      temperatureStart: values.temperatureStart,
      temperatureStep: values.temperatureStep,
    };

    if (allowedGates.includes('execute')) {
      payload.timeoutSeconds = values.timeoutSeconds;
    }

    if (machinesAvailable && values.machineId.trim().length > 0) {
      payload.machineId = values.machineId.trim();
    }

    if (isSelfServed) {
      await onSubmitGeneration(payload);
      return;
    }

    if (isServerEngine) {
      const trimmedName = values.modelName.trim();
      if (trimmedName.length === 0) {
        setError('modelName', { type: 'manual', message: copy.validation.modelNameRequired });
        return;
      }
      payload.modelName = trimmedName;
      await onSubmitGeneration(payload);
      return;
    }

    if (values.modelFile.trim().length === 0) {
      setError('modelFile', { type: 'manual', message: copy.validation.modelFileRequired });
      return;
    }
    payload.modelFile = values.modelFile;
    await onSubmitGeneration(payload);
  });

  const isBusy = isSubmitting || isJobRunning || missingLocalModel;

  return (
    <form
      onSubmit={(event) => void onSubmit(event)}
      noValidate
      className={cn(GLASS_PANEL_CLASS, 'space-y-5 p-6')}
    >
      <div>
        <h2 className="text-[17px] font-semibold tracking-tight text-ink">
          {copy.generateForm.heading}
        </h2>
        <p className="mt-0.5 text-xs text-muted">{copy.generateForm.subtitle}</p>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
        {machinesAvailable ? (
          <div className="min-w-0">
            <label htmlFor="vgen-machine" className="block text-xs font-medium text-muted">
              {copy.machineLabel}
            </label>
            <select
              id="vgen-machine"
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
              style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
              {...machineRegister}
            >
              {machines.map((machine) => (
                <option key={machine.id} value={machine.id}>
                  {machine.isLocal ? copy.localMachineOption : machine.name}
                </option>
              ))}
            </select>
          </div>
        ) : null}

        <div className="min-w-0">
          <label htmlFor="vgen-engine" className="block text-xs font-medium text-muted">
            {copy.generateForm.engineLabel}
          </label>
          <select
            id="vgen-engine"
            aria-invalid={errors.engine ? 'true' : undefined}
            className={cn(
              GLASS_INSET_CLASS,
              'mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
            )}
            style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
            {...register('engine')}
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

      {isSelfServed ? (
        <p className={cn(GLASS_INSET_CLASS, 'px-3.5 py-2.5 text-xs text-muted')}>
          {copy.generateForm.managedNotice}
        </p>
      ) : isServerEngine ? (
        <div className="min-w-0">
          <label htmlFor="vgen-model-name" className="block text-xs font-medium text-muted">
            {copy.generateForm.modelNameLabel}
          </label>
          <input
            id="vgen-model-name"
            type="text"
            autoComplete="off"
            spellCheck={false}
            placeholder={copy.generateForm.modelNamePlaceholder}
            aria-invalid={errors.modelName ? 'true' : undefined}
            className={cn(
              GLASS_INSET_CLASS,
              'mt-1.5 w-full px-3.5 py-2.5 font-mono text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
            )}
            {...register('modelName')}
          />
          {errors.modelName ? (
            <p className="mt-1.5 text-xs text-danger">{errors.modelName.message}</p>
          ) : null}
        </div>
      ) : missingLocalModel ? (
        <div className={cn(GLASS_INSET_CLASS, 'space-y-2 p-3.5 text-xs')}>
          <p className="font-medium text-ink">{copy.generateForm.noDownloadsTitle}</p>
          <p className="text-muted">{copy.generateForm.noDownloadsDescription}</p>
          <Link
            to="/setup"
            className="inline-flex items-center rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-medium text-ink transition-colors hover:border-white/30"
          >
            {copy.generateForm.goToSetup}
          </Link>
        </div>
      ) : (
        <div className="min-w-0">
          <label htmlFor="vgen-model-file" className="block text-xs font-medium text-muted">
            {copy.generateForm.modelFileLabel}
          </label>
          <select
            id="vgen-model-file"
            aria-invalid={errors.modelFile ? 'true' : undefined}
            className={cn(
              GLASS_INSET_CLASS,
              'mt-1.5 w-full px-3.5 py-2.5 font-mono text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
            )}
            style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
            {...register('modelFile')}
          >
            {engineDownloads.map((download) => {
              const path = buildModelFilePath(download);
              return (
                <option key={download.id} value={path}>
                  {path}
                </option>
              );
            })}
          </select>
          {errors.modelFile ? (
            <p className="mt-1.5 text-xs text-danger">{errors.modelFile.message}</p>
          ) : null}
        </div>
      )}

      <div className="min-w-0">
        <label htmlFor="vgen-prompt" className="block text-xs font-medium text-muted">
          {copy.generateForm.promptLabel}
        </label>
        <textarea
          id="vgen-prompt"
          rows={4}
          autoComplete="off"
          placeholder={copy.generateForm.promptPlaceholder}
          aria-invalid={errors.prompt ? 'true' : undefined}
          className={cn(
            GLASS_INSET_CLASS,
            'mt-1.5 w-full resize-y px-3.5 py-2.5 text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
          )}
          {...register('prompt')}
        />
        {errors.prompt ? <p className="mt-1.5 text-xs text-danger">{errors.prompt.message}</p> : null}
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <div className="min-w-0">
          <label htmlFor="vgen-prompt-format" className="block text-xs font-medium text-muted">
            {copy.generateForm.promptFormatLabel}
          </label>
          <select
            id="vgen-prompt-format"
            className={cn(
              GLASS_INSET_CLASS,
              'mt-1.5 w-full px-3 py-2 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
            )}
            style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
            {...register('promptFormat')}
          >
            <option value="chat">{copy.generateForm.promptFormatChat}</option>
            <option value="raw">{copy.generateForm.promptFormatRaw}</option>
          </select>
        </div>

        <div className="min-w-0">
          <label htmlFor="vgen-max-tokens" className="block text-xs font-medium text-muted">
            {copy.generateForm.maxTokensLabel}
          </label>
          <input
            id="vgen-max-tokens"
            type="number"
            inputMode="numeric"
            min={1}
            max={2048}
            step={1}
            autoComplete="off"
            aria-invalid={errors.maxTokens ? 'true' : undefined}
            className={cn(
              GLASS_INSET_CLASS,
              'mt-1.5 w-full px-3 py-2 font-mono text-xs tabular-nums text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
            )}
            {...register('maxTokens')}
          />
          {errors.maxTokens ? (
            <p className="mt-1 text-xs text-danger">{errors.maxTokens.message}</p>
          ) : null}
        </div>

        <div className="min-w-0">
          <label htmlFor="vgen-context" className="block text-xs font-medium text-muted">
            {copy.generateForm.contextLabel}
          </label>
          <input
            id="vgen-context"
            type="number"
            inputMode="numeric"
            min={256}
            max={131072}
            step={256}
            autoComplete="off"
            aria-invalid={errors.context ? 'true' : undefined}
            className={cn(
              GLASS_INSET_CLASS,
              'mt-1.5 w-full px-3 py-2 font-mono text-xs tabular-nums text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
            )}
            {...register('context')}
          />
          {errors.context ? <p className="mt-1 text-xs text-danger">{errors.context.message}</p> : null}
        </div>
      </div>

      <GateControlsSection
        idPrefix="vgen"
        copy={copy}
        languageValue={watchedLanguage}
        languageRegister={languageRegister}
        selectedGates={gatesField.value}
        onToggleGate={handleToggleGate}
        sandboxGatesAllowed={sandboxGatesAllowed}
        gatesError={errors.gates?.message}
        timeoutRegister={register('timeoutSeconds')}
        timeoutError={errors.timeoutSeconds?.message}
      />

      <div className="grid gap-3 sm:grid-cols-3">
        <div className="min-w-0">
          <label htmlFor="vgen-max-attempts" className="block text-xs font-medium text-muted">
            {copy.generateForm.maxAttemptsLabel}
          </label>
          <input
            id="vgen-max-attempts"
            type="number"
            inputMode="numeric"
            min={1}
            max={5}
            step={1}
            autoComplete="off"
            aria-invalid={errors.maxAttempts ? 'true' : undefined}
            className={cn(
              GLASS_INSET_CLASS,
              'mt-1.5 w-full px-3 py-2 font-mono text-xs tabular-nums text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
            )}
            {...register('maxAttempts')}
          />
          {errors.maxAttempts ? (
            <p className="mt-1 text-xs text-danger">{errors.maxAttempts.message}</p>
          ) : null}
        </div>

        <div className="min-w-0">
          <label htmlFor="vgen-temp-start" className="block text-xs font-medium text-muted">
            {copy.generateForm.temperatureStartLabel}
          </label>
          <input
            id="vgen-temp-start"
            type="number"
            inputMode="decimal"
            min={0}
            max={1}
            step={0.05}
            autoComplete="off"
            aria-invalid={errors.temperatureStart ? 'true' : undefined}
            className={cn(
              GLASS_INSET_CLASS,
              'mt-1.5 w-full px-3 py-2 font-mono text-xs tabular-nums text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
            )}
            {...register('temperatureStart')}
          />
          {errors.temperatureStart ? (
            <p className="mt-1 text-xs text-danger">{errors.temperatureStart.message}</p>
          ) : null}
        </div>

        <div className="min-w-0">
          <label htmlFor="vgen-temp-step" className="block text-xs font-medium text-muted">
            {copy.generateForm.temperatureStepLabel}
          </label>
          <input
            id="vgen-temp-step"
            type="number"
            inputMode="decimal"
            min={0.05}
            max={0.5}
            step={0.05}
            autoComplete="off"
            aria-invalid={errors.temperatureStep ? 'true' : undefined}
            className={cn(
              GLASS_INSET_CLASS,
              'mt-1.5 w-full px-3 py-2 font-mono text-xs tabular-nums text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
            )}
            {...register('temperatureStep')}
          />
          {errors.temperatureStep ? (
            <p className="mt-1 text-xs text-danger">{errors.temperatureStep.message}</p>
          ) : null}
        </div>
      </div>

      {submitError ? (
        <div
          role="alert"
          aria-live="polite"
          className="flex items-start gap-2 rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg p-3.5 text-xs text-bannerErrorTitle"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
          <div className="min-w-0 space-y-1">
            <p className="font-medium text-ink">{submitError.message}</p>
            {submitError.code ? (
              <p className="font-mono text-[11px] text-bannerErrorTitle">
                {copy.verifyForm.errorCodeLabel}:{' '}
                <code translate="no">{submitError.code}</code>
              </p>
            ) : null}
            {submitError.serverMessage && submitError.serverMessage !== submitError.message ? (
              <p className="break-words text-bannerErrorTitle">{submitError.serverMessage}</p>
            ) : null}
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
          {isSubmitting ? copy.generateForm.submittingButton : copy.generateForm.submitButton}
        </span>
      </button>
    </form>
  );
}
