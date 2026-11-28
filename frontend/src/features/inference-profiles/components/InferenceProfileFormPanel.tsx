import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle } from 'lucide-react';
import { useEffect, useMemo } from 'react';
import { useController, useForm } from 'react-hook-form';
import { GLASS_INSET_CLASS, GLASS_PANEL_CLASS, GlassPanel } from '@/components/ui/GlassPanel';
import { StatusPill, type StatusPillTone } from '@/components/ui/StatusPill';
import type { RegisteredEngine } from '@/features/engines/schemas';
import type { ValidationErrorItem } from '@/lib/http';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { formatEngineCapabilityLabel, formatProfileOptionsSummary } from '../format';
import type { ProfileFormErrorState } from '../hooks/useInferenceProfiles';
import {
  buildProfileUpdateDiff,
  createInferenceProfileFormSchema,
  formValuesToCreatePayload,
  type InferenceProfile,
  type InferenceProfileCreate,
  type InferenceProfileFormValues,
  type InferenceProfileUpdate,
} from '../schemas';

export interface InferenceProfileFormPanelProps {
  mode: 'create' | 'edit';
  editingProfile: InferenceProfile | null;
  engines: RegisteredEngine[];
  savedProfiles: InferenceProfile[];
  isSaving: boolean;
  formBannerError: ProfileFormErrorState | null;
  nameTakenError: string | null;
  serverValidationErrors: ValidationErrorItem[];
  onClearErrors: () => void;
  onCancel: () => void;
  onSubmitCreate: (payload: InferenceProfileCreate) => Promise<void>;
  onSubmitUpdate: (profileId: string, payload: InferenceProfileUpdate) => Promise<void>;
}

const KNOWN_FIELDS = new Set<keyof InferenceProfileFormValues>([
  'name',
  'engine',
  'kvCacheType',
  'cudaGraphs',
  'contextSize',
  'temperature',
  'topP',
  'topK',
]);

function mapValidationField(
  loc: Array<string | number>,
): keyof InferenceProfileFormValues | null {
  const leaf = String(loc[loc.length - 1] ?? '');
  if (KNOWN_FIELDS.has(leaf as keyof InferenceProfileFormValues)) {
    return leaf as keyof InferenceProfileFormValues;
  }
  return null;
}

function pickDefaultEngine(engines: RegisteredEngine[]): string {
  const llama = engines.find((e) => e.name === 'llama.cpp');
  if (llama) {
    return llama.name;
  }
  return engines[0]?.name ?? '';
}

function resolveRuntimeBadgeTone(engine: RegisteredEngine | undefined): StatusPillTone {
  if (!engine) {
    return 'neutral';
  }
  if (engine.kvCacheTypes.length > 0 && engine.cudaGraphs) {
    return 'success';
  }
  if (engine.kvCacheTypes.length > 0 || engine.cudaGraphs) {
    return 'info';
  }
  return 'neutral';
}

function buildInitialValues(
  mode: 'create' | 'edit',
  editingProfile: InferenceProfile | null,
  engines: RegisteredEngine[],
): InferenceProfileFormValues {
  if (mode === 'edit' && editingProfile) {
    return {
      name: editingProfile.name,
      engine: editingProfile.engine,
      kvCacheType: editingProfile.kvCacheType ?? '',
      cudaGraphs: editingProfile.cudaGraphs,
      contextSize: editingProfile.contextSize !== null ? String(editingProfile.contextSize) : '',
      temperature: editingProfile.temperature !== null ? String(editingProfile.temperature) : '',
      topP: editingProfile.topP !== null ? String(editingProfile.topP) : '',
      topK: editingProfile.topK !== null ? String(editingProfile.topK) : '',
    };
  }
  return {
    name: '',
    engine: pickDefaultEngine(engines),
    kvCacheType: '',
    cudaGraphs: false,
    contextSize: '',
    temperature: '',
    topP: '',
    topK: '',
  };
}

export function InferenceProfileFormPanel({
  mode,
  editingProfile,
  engines,
  savedProfiles,
  isSaving,
  formBannerError,
  nameTakenError,
  serverValidationErrors,
  onClearErrors,
  onCancel,
  onSubmitCreate,
  onSubmitUpdate,
}: InferenceProfileFormPanelProps) {
  const t = useT();
  const schema = useMemo(() => createInferenceProfileFormSchema(t), [t]);

  const initialValues = useMemo(
    () => buildInitialValues(mode, editingProfile, engines),
    [mode, editingProfile, engines],
  );

  const {
    control,
    register,
    handleSubmit,
    reset,
    watch,
    setValue,
    setError,
    formState: { errors },
  } = useForm<InferenceProfileFormValues>({
    resolver: zodResolver(schema),
    defaultValues: initialValues,
  });

  useEffect(() => {
    reset(initialValues);
  }, [initialValues, reset]);

  useEffect(() => {
    if (nameTakenError) {
      setError('name', { type: 'server', message: nameTakenError });
    }
  }, [nameTakenError, setError]);

  useEffect(() => {
    for (const item of serverValidationErrors) {
      const target = mapValidationField(item.loc);
      if (target) {
        setError(target, { type: 'server', message: item.msg });
      }
    }
  }, [serverValidationErrors, setError]);

  const { field: cudaGraphsField } = useController({
    name: 'cudaGraphs',
    control,
  });

  const selectedEngineName = watch('engine');
  const selectedEngineCaps = useMemo(
    () => engines.find((e) => e.name === selectedEngineName),
    [engines, selectedEngineName],
  );

  const hasKvOptions = (selectedEngineCaps?.kvCacheTypes.length ?? 0) > 0;
  const hasCudaGraphs = Boolean(selectedEngineCaps?.cudaGraphs);
  const showRuntimeGroup = hasKvOptions || hasCudaGraphs;

  const engineOptions = useMemo(() => {
    if (
      selectedEngineName &&
      !engines.some((engine) => engine.name === selectedEngineName)
    ) {
      return [
        ...engines,
        {
          name: selectedEngineName,
          version: '',
          installed: false,
          memoryOverheadBytes: 0,
          weightFormats: [],
          kvCacheTypes: [],
          minGpuArch: {},
          maxTokenProbabilities: 0,
          supportsToolCalls: false,
          cudaGraphs: false,
        },
      ];
    }
    return engines;
  }, [engines, selectedEngineName]);

  const engineRegister = register('engine', {
    onChange: (event: React.ChangeEvent<HTMLSelectElement>) => {
      onClearErrors();
      const nextEngine = event.target.value;
      const nextCaps = engines.find((e) => e.name === nextEngine);
      const currentKv = watch('kvCacheType');
      if (!nextCaps || !nextCaps.kvCacheTypes.includes(currentKv)) {
        setValue('kvCacheType', '', { shouldValidate: false });
      }
      if (!nextCaps || !nextCaps.cudaGraphs) {
        setValue('cudaGraphs', false, { shouldValidate: false });
      }
    },
  });

  const nameRegister = register('name', {
    onChange: () => {
      if (nameTakenError || formBannerError) {
        onClearErrors();
      }
    },
  });

  const formSubtitle = useMemo(() => {
    if (!showRuntimeGroup) {
      return t.inferenceProfiles.formSubtitleNoRuntime;
    }
    if (hasKvOptions && !hasCudaGraphs) {
      return t.inferenceProfiles.formSubtitleKvOnly;
    }
    if (!hasKvOptions && hasCudaGraphs) {
      return t.inferenceProfiles.formSubtitleCudaOnly;
    }
    return t.inferenceProfiles.formSubtitleDefault;
  }, [showRuntimeGroup, hasKvOptions, hasCudaGraphs, t]);

  const hasFieldErrors = Object.keys(errors).length > 0;

  const onSubmit = handleSubmit(async (values) => {
    onClearErrors();
    const caps = engines.find((e) => e.name === values.engine.trim());
    if (mode === 'edit' && editingProfile) {
      const diff = buildProfileUpdateDiff(editingProfile, values, caps);
      if (Object.keys(diff).length === 0) {
        onCancel();
        return;
      }
      await onSubmitUpdate(editingProfile.id, diff);
      return;
    }
    const payload = formValuesToCreatePayload(values, caps);
    await onSubmitCreate(payload);
  });

  const capabilityBadgeLabel = formatEngineCapabilityLabel(selectedEngineCaps, t);
  const capabilityBadgeTone = resolveRuntimeBadgeTone(selectedEngineCaps);

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      <div className="lg:col-span-7 xl:col-span-5">
        <form
          onSubmit={(event) => void onSubmit(event)}
          noValidate
          className={cn(GLASS_PANEL_CLASS, 'space-y-5 p-6')}
        >
          <div>
            <h2 className="text-[17px] font-semibold tracking-tight text-ink">
              {mode === 'edit' && editingProfile
                ? `${t.inferenceProfiles.formEditPrefix} ${editingProfile.name}`
                : t.inferenceProfiles.formNewHeading}
            </h2>
            <p className="mt-0.5 text-xs text-muted">{formSubtitle}</p>
          </div>

          <div>
            <label htmlFor="profile-name" className="block text-xs font-medium text-muted">
              {t.inferenceProfiles.nameLabel}
            </label>
            <input
              id="profile-name"
              type="text"
              autoComplete="off"
              placeholder={t.inferenceProfiles.namePlaceholder}
              aria-invalid={errors.name ? 'true' : undefined}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                errors.name && 'border-rose-400 bg-bannerErrorBg/75',
              )}
              {...nameRegister}
            />
            {errors.name ? (
              <p className="mt-1.5 text-xs text-danger">{errors.name.message}</p>
            ) : null}
          </div>

          <div>
            <div className="flex items-center justify-between gap-2">
              <label htmlFor="profile-engine" className="block text-xs font-medium text-muted">
                {t.inferenceProfiles.engineLabel}
              </label>
              <span className="text-[11px] text-muted">{capabilityBadgeLabel}</span>
            </div>
            <select
              id="profile-engine"
              aria-invalid={errors.engine ? 'true' : undefined}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
              style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
              {...engineRegister}
            >
              {engineOptions.length === 0 ? (
                <option value="">{t.inferenceProfiles.noEnginesOption}</option>
              ) : (
                engineOptions.map((engine) => (
                  <option key={engine.name} value={engine.name}>
                    {engine.name}
                  </option>
                ))
              )}
            </select>
            {errors.engine ? (
              <p className="mt-1.5 text-xs text-danger">{errors.engine.message}</p>
            ) : null}
            {!showRuntimeGroup && selectedEngineName ? (
              <p className="mt-1.5 text-[11.5px] text-muted">
                {`${t.inferenceProfiles.noRuntimeHelperPrefix} ${selectedEngineName}.`}
              </p>
            ) : null}
          </div>

          {showRuntimeGroup ? (
            <fieldset className="space-y-3.5 rounded-2xl border border-white/10 bg-white/[0.03] p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <legend className="text-xs font-semibold text-ink">
                  {t.inferenceProfiles.runtimeGroupTitle}
                </legend>
                <StatusPill tone={capabilityBadgeTone} label={capabilityBadgeLabel} />
              </div>

              {hasKvOptions && selectedEngineCaps ? (
                <div>
                  <label
                    htmlFor="profile-kv-cache"
                    className="block text-xs font-medium text-muted"
                  >
                    {t.inferenceProfiles.kvCacheLabel}
                  </label>
                  <select
                    id="profile-kv-cache"
                    className={cn(
                      GLASS_INSET_CLASS,
                      'mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                    )}
                    style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
                    {...register('kvCacheType')}
                  >
                    <option value="">{t.inferenceProfiles.kvDefaultOption}</option>
                    {selectedEngineCaps.kvCacheTypes.map((kvType) => (
                      <option key={kvType} value={kvType}>
                        {kvType}
                      </option>
                    ))}
                  </select>
                  <p className="mt-1.5 text-[11px] text-muted">
                    {`${t.inferenceProfiles.kvSupportedPrefix} ${selectedEngineCaps.kvCacheTypes.join(', ')}`}
                  </p>
                </div>
              ) : null}

              {hasCudaGraphs ? (
                <div className="flex items-center justify-between gap-3 pt-1">
                  <div className="min-w-0">
                    <label
                      htmlFor="profile-cuda-graphs"
                      className="block text-xs font-medium text-ink"
                    >
                      {t.inferenceProfiles.cudaGraphsLabel}
                    </label>
                    <p className="text-[11px] text-muted">
                      {t.inferenceProfiles.cudaGraphsHint}
                    </p>
                  </div>
                  <button
                    id="profile-cuda-graphs"
                    type="button"
                    role="switch"
                    aria-checked={cudaGraphsField.value}
                    onClick={() => cudaGraphsField.onChange(!cudaGraphsField.value)}
                    className={cn(
                      'relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                      cudaGraphsField.value ? 'bg-accent' : 'bg-white/15',
                    )}
                  >
                    <span
                      className={cn(
                        'inline-block h-4 w-4 transform rounded-full transition-transform',
                        cudaGraphsField.value
                          ? 'translate-x-6 bg-page'
                          : 'translate-x-1 bg-ink/80',
                      )}
                    />
                  </button>
                </div>
              ) : null}
            </fieldset>
          ) : null}

          <fieldset className="space-y-3 rounded-2xl border border-white/10 bg-white/[0.03] p-4">
            <div className="flex items-center justify-between gap-2">
              <legend className="text-xs font-semibold text-ink">
                {t.inferenceProfiles.samplingGroupTitle}
              </legend>
              <span className="text-[11px] text-muted">
                {t.inferenceProfiles.samplingAllOptional}
              </span>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="min-w-0">
                <label
                  htmlFor="profile-context-size"
                  className="block text-[11.5px] font-medium text-muted"
                >
                  {t.inferenceProfiles.contextSizeLabel}
                </label>
                <input
                  id="profile-context-size"
                  type="text"
                  inputMode="numeric"
                  autoComplete="off"
                  spellCheck={false}
                  placeholder={t.inferenceProfiles.contextSizePlaceholder}
                  aria-invalid={errors.contextSize ? 'true' : undefined}
                  className={cn(
                    GLASS_INSET_CLASS,
                    'mt-1.5 w-full px-3 py-2 font-mono text-xs tabular-nums text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                    errors.contextSize && 'border-rose-400 bg-bannerErrorBg/75',
                  )}
                  {...register('contextSize')}
                />
                {errors.contextSize ? (
                  <p className="mt-1 text-[11px] text-danger">{errors.contextSize.message}</p>
                ) : (
                  <p className="mt-1 text-[11px] text-muted">
                    {t.inferenceProfiles.contextSizeHelper}
                  </p>
                )}
              </div>

              <div className="min-w-0">
                <label
                  htmlFor="profile-temperature"
                  className="block text-[11.5px] font-medium text-muted"
                >
                  {t.inferenceProfiles.temperatureLabel}
                </label>
                <input
                  id="profile-temperature"
                  type="text"
                  inputMode="decimal"
                  autoComplete="off"
                  spellCheck={false}
                  placeholder={t.inferenceProfiles.temperaturePlaceholder}
                  aria-invalid={errors.temperature ? 'true' : undefined}
                  className={cn(
                    GLASS_INSET_CLASS,
                    'mt-1.5 w-full px-3 py-2 font-mono text-xs tabular-nums text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                    errors.temperature && 'border-rose-400 bg-bannerErrorBg/75',
                  )}
                  {...register('temperature')}
                />
                {errors.temperature ? (
                  <p className="mt-1 text-[11px] text-danger">{errors.temperature.message}</p>
                ) : (
                  <p className="mt-1 text-[11px] text-muted">
                    {t.inferenceProfiles.temperatureHelper}
                  </p>
                )}
              </div>

              <div className="min-w-0">
                <label
                  htmlFor="profile-top-p"
                  className="block text-[11.5px] font-medium text-muted"
                >
                  {t.inferenceProfiles.topPLabel}
                </label>
                <input
                  id="profile-top-p"
                  type="text"
                  inputMode="decimal"
                  autoComplete="off"
                  spellCheck={false}
                  placeholder={t.inferenceProfiles.topPPlaceholder}
                  aria-invalid={errors.topP ? 'true' : undefined}
                  className={cn(
                    GLASS_INSET_CLASS,
                    'mt-1.5 w-full px-3 py-2 font-mono text-xs tabular-nums text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                    errors.topP && 'border-rose-400 bg-bannerErrorBg/75',
                  )}
                  {...register('topP')}
                />
                {errors.topP ? (
                  <p className="mt-1 text-[11px] text-danger">{errors.topP.message}</p>
                ) : (
                  <p className="mt-1 text-[11px] text-muted">{t.inferenceProfiles.topPHelper}</p>
                )}
              </div>

              <div className="min-w-0">
                <label
                  htmlFor="profile-top-k"
                  className="block text-[11.5px] font-medium text-muted"
                >
                  {t.inferenceProfiles.topKLabel}
                </label>
                <input
                  id="profile-top-k"
                  type="text"
                  inputMode="numeric"
                  autoComplete="off"
                  spellCheck={false}
                  placeholder={t.inferenceProfiles.topKPlaceholder}
                  aria-invalid={errors.topK ? 'true' : undefined}
                  className={cn(
                    GLASS_INSET_CLASS,
                    'mt-1.5 w-full px-3 py-2 font-mono text-xs tabular-nums text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                    errors.topK && 'border-rose-400 bg-bannerErrorBg/75',
                  )}
                  {...register('topK')}
                />
                {errors.topK ? (
                  <p className="mt-1 text-[11px] text-danger">{errors.topK.message}</p>
                ) : (
                  <p className="mt-1 text-[11px] text-muted">{t.inferenceProfiles.topKHelper}</p>
                )}
              </div>
            </div>
          </fieldset>

          {hasFieldErrors ? (
            <p className="flex items-center gap-2 text-[11.5px] text-danger" aria-live="polite">
              <span className="h-2 w-2 shrink-0 rounded-full bg-rose-400" aria-hidden="true" />
              <span>{t.inferenceProfiles.validationSummary}</span>
            </p>
          ) : null}

          {formBannerError ? (
            <div
              role="alert"
              aria-live="polite"
              className="space-y-1 rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg p-3.5 text-xs text-bannerErrorTitle"
            >
              <div className="flex items-start gap-2">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
                <div className="min-w-0 space-y-1">
                  <p className="font-medium text-ink">{formBannerError.message}</p>
                  {formBannerError.serverMessage &&
                  formBannerError.serverMessage !== formBannerError.message ? (
                    <p className="break-words text-bannerErrorTitle">
                      {formBannerError.serverMessage}
                    </p>
                  ) : null}
                </div>
              </div>
            </div>
          ) : null}

          <div className="flex items-center gap-3">
            <button
              type="button"
              disabled={isSaving}
              onClick={onCancel}
              className="inline-flex h-11 shrink-0 items-center justify-center rounded-[14px] border border-white/20 bg-white/5 px-5 text-xs font-semibold text-ink transition-colors hover:border-white/35 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
            >
              {t.common.cancel}
            </button>
            <button
              type="submit"
              disabled={isSaving}
              className="inline-flex h-11 flex-1 items-center justify-center rounded-[14px] bg-accent px-4 text-[13.5px] font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50"
            >
              {isSaving
                ? t.inferenceProfiles.savingButton
                : mode === 'edit'
                  ? t.inferenceProfiles.saveChangesButton
                  : t.inferenceProfiles.saveProfileButton}
            </button>
          </div>
        </form>
      </div>

      <div className="lg:col-span-5 xl:col-span-7">
        <GlassPanel aria-labelledby="side-profiles-heading" className="space-y-4">
          <div>
            <h2
              id="side-profiles-heading"
              className="text-[17px] font-semibold tracking-tight text-ink"
            >
              {t.inferenceProfiles.listHeading}
            </h2>
            <p className="mt-0.5 text-xs text-muted">{t.inferenceProfiles.listSubtitle}</p>
          </div>

          {savedProfiles.length === 0 ? (
            <div className={cn(GLASS_INSET_CLASS, 'p-4 text-xs text-muted')}>
              {t.inferenceProfiles.sideEmpty}
            </div>
          ) : (
            <ul className="space-y-2.5">
              {savedProfiles.map((profile) => {
                const isEditingItem = mode === 'edit' && editingProfile?.id === profile.id;
                return (
                  <li
                    key={profile.id}
                    className={cn(
                      GLASS_INSET_CLASS,
                      'px-4 py-3',
                      isEditingItem && 'border-accent/60 bg-accent/[0.08]',
                    )}
                  >
                    <p translate="no" className="truncate text-[13px] font-semibold text-ink">
                      {profile.name} · {profile.engine}
                      {isEditingItem ? ` ${t.inferenceProfiles.editingTag}` : ''}
                    </p>
                    <p
                      translate="no"
                      className="mt-1 truncate font-mono text-[11.5px] text-muted"
                    >
                      {formatProfileOptionsSummary(profile, t, 'list')}
                    </p>
                  </li>
                );
              })}
            </ul>
          )}
        </GlassPanel>
      </div>
    </div>
  );
}
