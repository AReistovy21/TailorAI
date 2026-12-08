import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, Play } from 'lucide-react';
import { useEffect, useMemo } from 'react';
import { useForm } from 'react-hook-form';
import { Link } from 'react-router-dom';
import { GLASS_INSET_CLASS, GLASS_PANEL_CLASS } from '@/components/ui/GlassPanel';
import type { ModelDownloadRead } from '@/features/downloads/schemas';
import { ColabGpuPicker } from '@/features/machines/components/ColabGpuPicker';
import { useColabGpu } from '@/features/machines/hooks/useColabGpu';
import { useColabSpecs } from '@/features/machines/hooks/useColabSpecs';
import type { ColabGpuAccelerator, Machine, MachineTarget } from '@/features/machines/schemas';
import type { ValidationErrorItem } from '@/lib/http';
import { cn } from '@/lib/utils';
import { COLAB_MACHINE_ID, DEFAULT_COLAB_TRAINING_GPU } from '../constants';
import type { TrainingErrorState } from '../hooks/useTrainingSetup';
import { useTrainingT } from '../i18n';
import {
  createTrainingRunFormSchema,
  type TrainingCreate,
  type TrainingDataset,
  type TrainingGate,
  type TrainingRunFormValues,
} from '../schemas';

export interface TrainingRunFormProps {
  folderDownloads: ModelDownloadRead[];
  datasets: TrainingDataset[];
  preferredDatasetId: string | null;
  machines: Machine[];
  machinesAvailable: boolean;
  colabConnected?: boolean;
  onColabNotConnected?: () => void;
  targets?: MachineTarget[];
  selectedMachineId: string;
  onMachineChange: (machineId: string) => void;
  qloraGate: TrainingGate | null;
  lora16Gate: TrainingGate | null;
  isSubmitting: boolean;
  isJobRunning: boolean;
  submitError: TrainingErrorState | null;
  validationErrors: ValidationErrorItem[];
  onSubmitRun: (payload: TrainingCreate) => Promise<void>;
}

const KNOWN_FIELDS = new Set<keyof TrainingRunFormValues>([
  'baseModel',
  'datasetId',
  'machineId',
  'method',
  'rank',
  'alpha',
  'learningRate',
  'epochs',
  'batchSize',
  'maxSeqLength',
  'maxSteps',
  'seed',
]);

function mapServerField(loc: Array<string | number>): keyof TrainingRunFormValues | null {
  const leaf = String(loc[loc.length - 1] ?? '');
  return KNOWN_FIELDS.has(leaf as keyof TrainingRunFormValues)
    ? (leaf as keyof TrainingRunFormValues)
    : null;
}

export function TrainingRunForm({
  folderDownloads,
  datasets,
  preferredDatasetId,
  machines,
  machinesAvailable,
  colabConnected = false,
  onColabNotConnected,
  targets = [],
  selectedMachineId,
  onMachineChange,
  qloraGate,
  lora16Gate,
  isSubmitting,
  isJobRunning,
  submitError,
  validationErrors,
  onSubmitRun,
}: TrainingRunFormProps) {
  const { tt } = useTrainingT();
  const isColabSelected = colabConnected && selectedMachineId === COLAB_MACHINE_ID;

  const colabSpecs = useColabSpecs({
    enabled: isColabSelected,
    onNotConnected: onColabNotConnected,
  });

  const orderedEligibleGpus = useMemo<ColabGpuAccelerator[]>(() => {
    const gpus = [...colabSpecs.eligibleGpus];
    const defaultIndex = gpus.indexOf(DEFAULT_COLAB_TRAINING_GPU);
    if (defaultIndex > 0) {
      gpus.splice(defaultIndex, 1);
      gpus.unshift(DEFAULT_COLAB_TRAINING_GPU);
    }
    return gpus;
  }, [colabSpecs.eligibleGpus]);

  const colabGpu = useColabGpu(orderedEligibleGpus, colabSpecs.status === 'ready');

  const schema = useMemo(
    () => createTrainingRunFormSchema(tt, { isColab: isColabSelected }),
    [tt, isColabSelected],
  );

  const defaultBaseModel = folderDownloads[0]?.modelId ?? '';
  const defaultDatasetId = preferredDatasetId ?? datasets[0]?.id ?? '';

  const {
    register,
    handleSubmit,
    getValues,
    setValue,
    setError,
    watch,
    formState: { errors },
  } = useForm<TrainingRunFormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      baseModel: defaultBaseModel,
      datasetId: defaultDatasetId,
      machineId: selectedMachineId,
      method: 'qlora',
      rank: '16',
      alpha: '32',
      learningRate: '0.0002',
      epochs: '1',
      batchSize: '4',
      maxSeqLength: '1024',
      maxSteps: '',
      seed: '42',
    },
  });

  useEffect(() => {
    if (isColabSelected) {
      return;
    }
    const validModels = new Set(folderDownloads.map((item) => item.modelId));
    if (!validModels.has(getValues('baseModel')) && defaultBaseModel) {
      setValue('baseModel', defaultBaseModel, { shouldValidate: false });
    }
  }, [isColabSelected, folderDownloads, defaultBaseModel, getValues, setValue]);

  useEffect(() => {
    if (preferredDatasetId && datasets.some((item) => item.id === preferredDatasetId)) {
      setValue('datasetId', preferredDatasetId, { shouldValidate: true });
      return;
    }
    const validDatasets = new Set(datasets.map((item) => item.id));
    if (!validDatasets.has(getValues('datasetId'))) {
      setValue('datasetId', datasets[0]?.id ?? '', { shouldValidate: false });
    }
  }, [datasets, preferredDatasetId, getValues, setValue]);

  useEffect(() => {
    if (!colabConnected && selectedMachineId === COLAB_MACHINE_ID) {
      const local = machines.find((m) => m.isLocal);
      onMachineChange(local?.id ?? machines[0]?.id ?? '');
    }
  }, [colabConnected, selectedMachineId, machines, onMachineChange]);

  useEffect(() => {
    setValue('machineId', selectedMachineId, { shouldValidate: false });
  }, [selectedMachineId, setValue]);

  useEffect(() => {
    for (const item of validationErrors) {
      const target = mapServerField(item.loc);
      if (target) {
        setError(target, { type: 'server', message: item.msg });
      }
    }
  }, [validationErrors, setError]);

  const selectedMethod = watch('method');
  const activeGate = selectedMethod === 'qlora' ? qloraGate : lora16Gate;

  const onValidSubmit = async (values: TrainingRunFormValues) => {
    const trimmedMaxSteps = values.maxSteps.trim();
    const payload: TrainingCreate = {
      baseModel: values.baseModel.trim(),
      datasetId: values.datasetId.trim(),
      method: values.method,
      rank: Number(values.rank.trim()),
      alpha: Number(values.alpha.trim()),
      learningRate: Number(values.learningRate.trim()),
      epochs: Number(values.epochs.trim()),
      batchSize: Number(values.batchSize.trim()),
      maxSeqLength: Number(values.maxSeqLength.trim()),
      maxSteps: trimmedMaxSteps.length > 0 ? Number(trimmedMaxSteps) : null,
      seed: Number(values.seed.trim()),
    };
    if (isColabSelected) {
      payload.machineId = COLAB_MACHINE_ID;
      if (colabGpu.selectedAccelerator) {
        payload.accelerator = colabGpu.selectedAccelerator;
      }
    } else if (machinesAvailable) {
      const trimmedMachine = values.machineId.trim();
      const safeMachineId =
        trimmedMachine.length > 0 && trimmedMachine !== COLAB_MACHINE_ID
          ? trimmedMachine
          : (machines.find((m) => m.isLocal)?.id ?? machines[0]?.id ?? '');
      if (safeMachineId.length > 0) {
        payload.machineId = safeMachineId;
      }
    }
    await onSubmitRun(payload);
  };

  const machineRegister = register('machineId', {
    onChange: (event: React.ChangeEvent<HTMLSelectElement>) => {
      onMachineChange(event.target.value);
    },
  });

  const isBusy = isSubmitting || isJobRunning;
  const isColabSubmitBlocked =
    isColabSelected && (colabSpecs.status !== 'ready' || !colabGpu.selectedAccelerator);

  return (
    <section aria-labelledby="training-form-heading">
      <form
        onSubmit={(event) => void handleSubmit(onValidSubmit)(event)}
        noValidate
        className={cn(GLASS_PANEL_CLASS, 'space-y-4 p-6')}
      >
        <div>
          <h2
            id="training-form-heading"
            className="text-[17px] font-semibold tracking-tight text-ink"
          >
            {tt.form.heading}
          </h2>
          <p className="mt-0.5 text-xs text-muted">{tt.form.subtitle}</p>
        </div>

        <div className="min-w-0">
          <label htmlFor="train-base-model" className="block text-xs font-medium text-muted">
            {isColabSelected ? tt.form.colabBaseModelLabel : tt.form.baseModelLabel}
          </label>
          {isColabSelected ? (
            <>
              <input
                id="train-base-model"
                type="text"
                autoComplete="off"
                spellCheck={false}
                placeholder={tt.form.colabBaseModelPlaceholder}
                aria-invalid={errors.baseModel ? 'true' : undefined}
                className={cn(
                  GLASS_INSET_CLASS,
                  'mt-1.5 w-full px-3.5 py-2.5 font-mono text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                )}
                {...register('baseModel')}
              />
              <p className="mt-1.5 text-[11px] text-muted">{tt.form.colabBaseModelHint}</p>
              {folderDownloads.length > 0 ? (
                <select
                  aria-label={tt.form.localFoldersDisabledLabel}
                  disabled
                  value=""
                  className={cn(
                    GLASS_INSET_CLASS,
                    'mt-2 w-full px-3.5 py-2 text-xs text-muted opacity-55 disabled:cursor-not-allowed',
                  )}
                  style={{ backgroundColor: '#0e0f12', color: '#9ca3af' }}
                >
                  <option value="">{tt.form.localFoldersDisabledLabel}</option>
                  {folderDownloads.map((download) => (
                    <option key={download.id} value={download.modelId}>
                      {download.modelId}
                    </option>
                  ))}
                </select>
              ) : null}
            </>
          ) : (
            <select
              id="train-base-model"
              aria-invalid={errors.baseModel ? 'true' : undefined}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
              style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
              {...register('baseModel')}
            >
              {folderDownloads.map((download) => (
                <option key={download.id} value={download.modelId}>
                  {download.modelId}
                </option>
              ))}
            </select>
          )}
          {errors.baseModel ? (
            <p className="mt-1.5 text-xs text-danger">{errors.baseModel.message}</p>
          ) : null}
        </div>

        <div className="min-w-0">
          <label htmlFor="train-dataset" className="block text-xs font-medium text-muted">
            {tt.form.datasetLabel}
          </label>
          <select
            id="train-dataset"
            disabled={datasets.length === 0}
            aria-invalid={errors.datasetId ? 'true' : undefined}
            className={cn(
              GLASS_INSET_CLASS,
              'mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-65',
            )}
            style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
            {...register('datasetId')}
          >
            {datasets.length === 0 ? (
              <option value="">{tt.form.noDatasetOption}</option>
            ) : (
              datasets.map((dataset) => (
                <option key={dataset.id} value={dataset.id}>
                  {`${dataset.name} (${dataset.format})`}
                </option>
              ))
            )}
          </select>
          {errors.datasetId ? (
            <p className="mt-1.5 text-xs text-danger">{errors.datasetId.message}</p>
          ) : null}
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
          <div className="min-w-0">
            <label htmlFor="train-machine" className="block text-xs font-medium text-muted">
              {tt.form.machineLabel}
            </label>
            <select
              id="train-machine"
              disabled={!machinesAvailable && !colabConnected}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-65',
              )}
              style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
              {...machineRegister}
            >
              {machinesAvailable || colabConnected ? (
                <>
                  {machines.map((machine) => (
                    <option key={machine.id} value={machine.id}>
                      {machine.isLocal ? tt.form.localMachineOption : machine.name}
                    </option>
                  ))}
                  {colabConnected && !machines.some((m) => m.id === COLAB_MACHINE_ID) ? (
                    <option
                      value={COLAB_MACHINE_ID}
                      disabled={targets.some(
                        (target) => target.kind === 'colab' && target.canRun === false,
                      )}
                    >
                      {tt.form.colabMachineOption}
                    </option>
                  ) : null}
                </>
              ) : (
                <option value="">{tt.form.localMachineOption}</option>
              )}
            </select>
          </div>

          <div className="min-w-0">
            <label htmlFor="train-method" className="block text-xs font-medium text-muted">
              {tt.form.methodLabel}
            </label>
            <select
              id="train-method"
              aria-invalid={errors.method ? 'true' : undefined}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
              style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
              {...register('method')}
            >
              <option value="qlora">{tt.form.methodQlora}</option>
              <option value="lora16">{tt.form.methodLora16}</option>
            </select>
            {errors.method ? (
              <p className="mt-1.5 text-xs text-danger">{errors.method.message}</p>
            ) : null}
          </div>
        </div>

        {isColabSelected ? (
          <ColabGpuPicker
            status={colabSpecs.status}
            eligibleGpus={orderedEligibleGpus}
            selectedChoice={colabGpu.selectedChoice}
            onSelectChoice={colabGpu.selectChoice}
            onRetry={colabSpecs.refresh}
            errorMessage={colabSpecs.errorMessage}
            showConnectLink
            radioGroupName="training-colab-gpu"
          />
        ) : null}

        {!isColabSelected && activeGate && !activeGate.allowed ? (
          <p className="text-xs text-amber-300">{tt.form.methodBlockedHint}</p>
        ) : null}

        <div className="grid grid-cols-2 gap-3">
          <div className="min-w-0">
            <label htmlFor="train-rank" className="block text-xs font-medium text-muted">
              {tt.form.rankLabel}
            </label>
            <input
              id="train-rank"
              type="number"
              inputMode="numeric"
              min={4}
              max={128}
              step={1}
              autoComplete="off"
              aria-invalid={errors.rank ? 'true' : undefined}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2 font-mono text-xs tabular-nums text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
              {...register('rank')}
            />
            {errors.rank ? (
              <p className="mt-1 text-xs text-danger">{errors.rank.message}</p>
            ) : null}
          </div>

          <div className="min-w-0">
            <label htmlFor="train-alpha" className="block text-xs font-medium text-muted">
              {tt.form.alphaLabel}
            </label>
            <input
              id="train-alpha"
              type="number"
              inputMode="numeric"
              min={1}
              max={512}
              step={1}
              autoComplete="off"
              aria-invalid={errors.alpha ? 'true' : undefined}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2 font-mono text-xs tabular-nums text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
              {...register('alpha')}
            />
            {errors.alpha ? (
              <p className="mt-1 text-xs text-danger">{errors.alpha.message}</p>
            ) : null}
          </div>

          <div className="min-w-0">
            <label htmlFor="train-lr" className="block text-xs font-medium text-muted">
              {tt.form.learningRateLabel}
            </label>
            <input
              id="train-lr"
              type="number"
              inputMode="decimal"
              step="any"
              autoComplete="off"
              aria-invalid={errors.learningRate ? 'true' : undefined}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2 font-mono text-xs tabular-nums text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
              {...register('learningRate')}
            />
            {errors.learningRate ? (
              <p className="mt-1 text-xs text-danger">{errors.learningRate.message}</p>
            ) : null}
          </div>

          <div className="min-w-0">
            <label htmlFor="train-epochs" className="block text-xs font-medium text-muted">
              {tt.form.epochsLabel}
            </label>
            <input
              id="train-epochs"
              type="number"
              inputMode="numeric"
              min={1}
              max={10}
              step={1}
              autoComplete="off"
              aria-invalid={errors.epochs ? 'true' : undefined}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2 font-mono text-xs tabular-nums text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
              {...register('epochs')}
            />
            {errors.epochs ? (
              <p className="mt-1 text-xs text-danger">{errors.epochs.message}</p>
            ) : null}
          </div>

          <div className="min-w-0">
            <label htmlFor="train-batch-size" className="block text-xs font-medium text-muted">
              {tt.form.batchSizeLabel}
            </label>
            <input
              id="train-batch-size"
              type="number"
              inputMode="numeric"
              min={1}
              max={64}
              step={1}
              autoComplete="off"
              aria-invalid={errors.batchSize ? 'true' : undefined}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2 font-mono text-xs tabular-nums text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
              {...register('batchSize')}
            />
            {errors.batchSize ? (
              <p className="mt-1 text-xs text-danger">{errors.batchSize.message}</p>
            ) : null}
          </div>

          <div className="min-w-0">
            <label htmlFor="train-max-seq-length" className="block text-xs font-medium text-muted">
              {tt.form.maxSeqLengthLabel}
            </label>
            <input
              id="train-max-seq-length"
              type="number"
              inputMode="numeric"
              min={128}
              max={8192}
              step={1}
              autoComplete="off"
              aria-invalid={errors.maxSeqLength ? 'true' : undefined}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2 font-mono text-xs tabular-nums text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
              {...register('maxSeqLength')}
            />
            {errors.maxSeqLength ? (
              <p className="mt-1 text-xs text-danger">{errors.maxSeqLength.message}</p>
            ) : null}
          </div>

          <div className="min-w-0">
            <div className="flex items-center justify-between gap-1">
              <label htmlFor="train-max-steps" className="block text-xs font-medium text-muted">
                {tt.form.maxStepsLabel}
              </label>
              <span className="text-[10.5px] text-faint">{tt.form.maxStepsHint}</span>
            </div>
            <input
              id="train-max-steps"
              type="number"
              inputMode="numeric"
              min={1}
              max={100000}
              step={1}
              autoComplete="off"
              placeholder={tt.form.maxStepsPlaceholder}
              aria-invalid={errors.maxSteps ? 'true' : undefined}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2 font-mono text-xs tabular-nums text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
              {...register('maxSteps')}
            />
            {errors.maxSteps ? (
              <p className="mt-1 text-xs text-danger">{errors.maxSteps.message}</p>
            ) : null}
          </div>

          <div className="min-w-0">
            <label htmlFor="train-seed" className="block text-xs font-medium text-muted">
              {tt.form.seedLabel}
            </label>
            <input
              id="train-seed"
              type="number"
              inputMode="numeric"
              min={0}
              max={2147483647}
              step={1}
              autoComplete="off"
              aria-invalid={errors.seed ? 'true' : undefined}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2 font-mono text-xs tabular-nums text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
              {...register('seed')}
            />
            {errors.seed ? (
              <p className="mt-1 text-xs text-danger">{errors.seed.message}</p>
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
              {submitError.code === 'colab_not_connected' ? (
                <p>
                  <Link
                    to="/machines"
                    className="font-semibold text-accent underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  >
                    {tt.form.connectColabLink}
                  </Link>
                </p>
              ) : null}
              {submitError.code ? (
                <p className="font-mono text-[11px] text-bannerErrorTitle">
                  {tt.form.errorCodeLabel}: <code translate="no">{submitError.code}</code>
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
          disabled={isBusy || datasets.length === 0 || isColabSubmitBlocked}
          className="inline-flex w-full items-center justify-center gap-2 rounded-[14px] bg-accent px-4 py-3 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Play className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{isSubmitting ? tt.form.submittingButton : tt.form.submitButton}</span>
        </button>
      </form>
    </section>
  );
}
