import { CollapsibleSection } from './CollapsibleSection';
import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, CheckCircle2, RefreshCw, ShieldAlert } from 'lucide-react';
import { useMemo } from 'react';
import { useForm } from 'react-hook-form';
import { Badge } from '@/components/ui/badge';
import type { RegisteredEngine } from '@/features/engines/schemas';
import { useLanguage } from '@/lib/i18n';
import { formatBytes } from '../format';
import type {
  CompatibilityQueryState,
  EngineCompatibilityEntry,
} from '../hooks/useCompatibilityCheck';
import type { RegisteredEnginesStatus } from '../hooks/useRegisteredEngines';
import {
  type CompatibilityCheckFormValues,
  createCompatibilityCheckFormSchema,
} from '../schemas';

export interface RegisteredEnginesSectionProps {
  engines: RegisteredEngine[];
  status: RegisteredEnginesStatus;
  errorMessage: string | null;
  onRetry: () => Promise<void>;
  compatibilityResults: Record<string, EngineCompatibilityEntry>;
  isCheckingCompatibility: boolean;
  compatibilityGlobalError: string | null;
  lastCompatibilityQuery: CompatibilityQueryState | null;
  onCheckCompatibility: (
    engines: RegisteredEngine[],
    query: CompatibilityQueryState,
  ) => Promise<void>;
}

function CompatibilityVerdict({ entry }: { entry: EngineCompatibilityEntry }) {
  const t = useLanguage().t;

  if (entry.status === 'error') {
    return (
      <div
        role="alert"
        className="mt-4 flex items-start gap-2 rounded-xl border border-statusDanger/40 bg-statusDanger/10 p-3 text-xs text-statusDanger"
      >
        <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span className="break-words">{entry.message}</span>
      </div>
    );
  }

  const { data } = entry;
  if (data.enabled) {
    return (
      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-statusSuccess/30 bg-statusSuccess/10 p-3 text-xs text-statusSuccess">
        <div className="flex items-center gap-2">
          <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span className="font-medium">{t.machines.compatCompatible}</span>
        </div>
        {data.weightFormat ? (
          <Badge translate="no" variant="success">
            {data.weightFormat}
          </Badge>
        ) : null}
      </div>
    );
  }

  return (
    <div className="mt-4 rounded-xl border border-statusDanger/40 bg-statusDanger/10 p-3 text-xs text-statusDanger">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 font-medium">
          <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{t.machines.compatBlocked}</span>
        </div>
        {data.weightFormat ? (
          <Badge translate="no" variant="danger">
            {data.weightFormat}
          </Badge>
        ) : null}
      </div>
      {data.blockedReason ? (
        <p className="mt-1.5 break-words text-red-200">{data.blockedReason}</p>
      ) : null}
    </div>
  );
}

function RegisteredEngineCard({
  engine,
  compatibility,
}: {
  engine: RegisteredEngine;
  compatibility?: EngineCompatibilityEntry;
}) {
  const { language, t } = useLanguage();
  const minArchEntries = Object.entries(engine.minGpuArch).sort(([a], [b]) => a.localeCompare(b));

  return (
    <li className="rounded-2xl border border-borderSubtle bg-surface p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 translate="no" className="truncate text-base font-semibold text-[#F8FAFC]">
            {engine.name}
          </h3>
          <p translate="no" className="mt-0.5 font-mono text-xs text-[#64748B]">
            v{engine.version}
          </p>
        </div>
        <Badge variant={engine.installed ? 'success' : 'warning'}>
          {engine.installed ? t.machines.installedBadge : t.machines.declaredOnlyBadge}
        </Badge>
      </div>

      <dl className="mt-4 space-y-3 text-xs">
        <div>
          <dt className="text-[#94A3B8]">{t.machines.supportedWeightFormats}</dt>
          <dd className="mt-1.5 flex flex-wrap gap-1.5">
            {engine.weightFormats.length === 0 ? (
              <span className="text-[#64748B]">{t.machines.noneLabel}</span>
            ) : (
              engine.weightFormats.map((format) => (
                <Badge key={format} translate="no" variant="neutral">
                  {format}
                </Badge>
              ))
            )}
          </dd>
        </div>

        <div>
          <dt className="text-[#94A3B8]">{t.machines.kvCacheTypes}</dt>
          <dd className="mt-1.5 flex flex-wrap gap-1.5">
            {engine.kvCacheTypes.length === 0 ? (
              <span className="text-[#64748B]">{t.machines.noneLabel}</span>
            ) : (
              engine.kvCacheTypes.map((kvType) => (
                <Badge key={kvType} translate="no" variant="neutral">
                  {kvType}
                </Badge>
              ))
            )}
          </dd>
        </div>

        <div>
          <dt className="text-[#94A3B8]">{t.machines.minGpuArch}</dt>
          <dd className="mt-1.5 flex flex-wrap gap-1.5">
            {minArchEntries.length === 0 ? (
              <span className="text-[#F8FAFC]">{t.machines.anyGpuOrCpu}</span>
            ) : (
              minArchEntries.map(([format, arch]) => (
                <Badge
                  key={format}
                  translate="no"
                  variant="info"
                  className="font-mono tabular-nums"
                >
                  {format} ≥ {arch}
                </Badge>
              ))
            )}
          </dd>
        </div>

        <div className="grid grid-cols-3 gap-2 rounded-xl border border-borderSubtle bg-elevated p-3">
          <div className="min-w-0">
            <dt className="truncate text-[#94A3B8]">{t.machines.overheadLabel}</dt>
            <dd className="mt-1 font-mono font-medium tabular-nums text-[#F8FAFC]">
              {formatBytes(engine.memoryOverheadBytes, language, t)}
            </dd>
          </div>
          <div className="min-w-0">
            <dt className="truncate text-[#94A3B8]">{t.machines.logprobsLabel}</dt>
            <dd className="mt-1 font-mono font-medium tabular-nums text-[#F8FAFC]">
              {engine.maxTokenProbabilities > 0
                ? `Top-${engine.maxTokenProbabilities}`
                : t.machines.noneLabel}
            </dd>
          </div>
          <div className="min-w-0">
            <dt className="truncate text-[#94A3B8]">{t.machines.toolCallLabel}</dt>
            <dd className="mt-1 font-medium text-[#F8FAFC]">
              {engine.supportsToolCalls ? t.machines.yesLabel : t.machines.noLabel}
            </dd>
          </div>
        </div>
      </dl>

      {compatibility ? <CompatibilityVerdict entry={compatibility} /> : null}
    </li>
  );
}

export function RegisteredEnginesSection({
  engines,
  status,
  errorMessage,
  onRetry,
  compatibilityResults,
  isCheckingCompatibility,
  compatibilityGlobalError,
  lastCompatibilityQuery,
  onCheckCompatibility,
}: RegisteredEnginesSectionProps) {
  const t = useLanguage().t;
  const schema = useMemo(() => createCompatibilityCheckFormSchema(t), [t]);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<CompatibilityCheckFormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      weightFile: '',
      gpuArch: '',
    },
  });

  const onSubmit = handleSubmit(async (values) => {
    await onCheckCompatibility(engines, {
      weightFile: values.weightFile,
      gpuArch: values.gpuArch.length > 0 ? values.gpuArch : undefined,
    });
  });

  return (
    <CollapsibleSection
      headingId="registered-engines-heading"
      heading={t.machines.registeredHeading}
      subtitle={t.machines.registeredSubtitle}
    >
      <form
        onSubmit={(event) => void onSubmit(event)}
        noValidate
        className="rounded-2xl border border-borderSubtle bg-surface p-4"
      >
        <div className="grid gap-3 sm:grid-cols-[1fr_220px_auto] sm:items-end">
          <div>
            <label htmlFor="compat-weight-file" className="block text-xs font-medium text-[#94A3B8]">
              {t.machines.weightFileLabel}
            </label>
            <input
              id="compat-weight-file"
              type="text"
              autoComplete="off"
              spellCheck={false}
              placeholder={t.machines.weightFilePlaceholder}
              aria-invalid={errors.weightFile ? 'true' : undefined}
              className="mt-1.5 w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 font-mono text-xs text-[#F8FAFC] placeholder:text-[#64748B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
              {...register('weightFile')}
            />
          </div>

          <div>
            <label htmlFor="compat-gpu-arch" className="block text-xs font-medium text-[#94A3B8]">
              {t.machines.cudaArchLabel}
            </label>
            <input
              id="compat-gpu-arch"
              type="text"
              autoComplete="off"
              spellCheck={false}
              placeholder={t.machines.cudaArchPlaceholder}
              aria-invalid={errors.gpuArch ? 'true' : undefined}
              className="mt-1.5 w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 font-mono text-xs text-[#F8FAFC] placeholder:text-[#64748B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
              {...register('gpuArch')}
            />
          </div>

          <button
            type="submit"
            disabled={isCheckingCompatibility}
            className="inline-flex h-[34px] items-center justify-center rounded-lg bg-primary px-4 text-xs font-medium text-white transition-colors hover:bg-primaryBright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright disabled:opacity-50"
          >
            {isCheckingCompatibility ? t.machines.checkingCompat : t.machines.checkCompatButton}
          </button>
        </div>

        {errors.weightFile ? (
          <p className="mt-2 text-xs text-statusDanger">{errors.weightFile.message}</p>
        ) : null}
        {errors.gpuArch ? (
          <p className="mt-1 text-xs text-statusDanger">{errors.gpuArch.message}</p>
        ) : null}
        {compatibilityGlobalError ? (
          <p role="alert" aria-live="polite" className="mt-2 text-xs text-statusDanger">
            {compatibilityGlobalError}
          </p>
        ) : null}
        {lastCompatibilityQuery ? (
          <p aria-live="polite" className="mt-2 text-xs text-[#94A3B8]">
            {t.machines.compatResultFor}{' '}
            <code translate="no" className="font-mono text-[#F8FAFC]">
              {lastCompatibilityQuery.weightFile}
            </code>
            {lastCompatibilityQuery.gpuArch ? (
              <>
                {' '}
                {t.machines.onCudaGpu}{' '}
                <code translate="no" className="font-mono text-[#F8FAFC]">
                  {lastCompatibilityQuery.gpuArch}
                </code>
              </>
            ) : null}
            .
          </p>
        ) : null}
      </form>

      {status === 'loading' ? (
        <div className="rounded-2xl border border-borderSubtle bg-surface p-6 text-sm text-[#94A3B8]">
          {t.machines.registeredLoading}
        </div>
      ) : null}

      {status === 'error' ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-statusDanger/40 bg-statusDanger/10 p-6 text-sm text-statusDanger"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{errorMessage ?? t.machines.registeredLoadError}</span>
          </div>
          <button
            type="button"
            onClick={() => void onRetry()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-borderSubtle bg-elevated px-3 py-1.5 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.common.retry}</span>
          </button>
        </div>
      ) : null}

      {status === 'ready' && engines.length === 0 ? (
        <div className="rounded-2xl border border-borderSubtle bg-surface p-6 text-sm text-[#94A3B8]">
          {t.machines.registeredEmpty}
        </div>
      ) : null}

      {status === 'ready' && engines.length > 0 ? (
        <ul className="grid gap-4 md:grid-cols-2">
          {engines.map((engine) => (
            <RegisteredEngineCard
              key={`${engine.name}-${engine.version}`}
              engine={engine}
              compatibility={compatibilityResults[engine.name]}
            />
          ))}
        </ul>
      ) : null}
    </CollapsibleSection>
  );
}
