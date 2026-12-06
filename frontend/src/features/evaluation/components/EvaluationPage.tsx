import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, Play, RefreshCw, Terminal } from 'lucide-react';
import { useEffect, useMemo } from 'react';
import { useForm } from 'react-hook-form';
import { Link } from 'react-router-dom';
import { GLASS_INSET_CLASS, GlassPanel } from '@/components/ui/GlassPanel';
import { JobProgressCard } from '@/features/jobs/components/JobProgressCard';
import { formatArtifactDisplayName } from '@/features/quantization/format';
import { useArtifacts } from '@/features/quantization/hooks/useArtifacts';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import {
  createEvaluationFormSchema,
  type EvaluationFormValues,
  useEvaluationCompare,
  useEvaluationJob,
} from '../api';
import { ComparisonPanel } from './ComparisonPanel';

const KNOWN_EVAL_FIELDS = new Set<keyof EvaluationFormValues>([
  'artifactId',
  'benchmark',
  'limit',
]);

function mapServerEvalField(loc: Array<string | number>): keyof EvaluationFormValues | null {
  const leaf = String(loc[loc.length - 1] ?? '');
  return KNOWN_EVAL_FIELDS.has(leaf as keyof EvaluationFormValues)
    ? (leaf as keyof EvaluationFormValues)
    : null;
}

export function EvaluationPage() {
  const t = useT();
  const artifactsState = useArtifacts();
  const evalJob = useEvaluationJob();
  const compareState = useEvaluationCompare();

  const schema = useMemo(() => createEvaluationFormSchema(t), [t]);
  const defaultArtifactId = artifactsState.artifacts[0]?.id ?? '';

  const {
    register,
    handleSubmit,
    getValues,
    setValue,
    setError,
    formState: { errors },
  } = useForm<EvaluationFormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      artifactId: defaultArtifactId,
      benchmark: '',
      limit: '',
    },
  });

  useEffect(() => {
    const ids = new Set(artifactsState.artifacts.map((item) => item.id));
    if (!ids.has(getValues('artifactId')) && defaultArtifactId) {
      setValue('artifactId', defaultArtifactId, { shouldValidate: false });
    }
  }, [artifactsState.artifacts, defaultArtifactId, getValues, setValue]);

  useEffect(() => {
    for (const item of evalJob.validationErrors) {
      const field = mapServerEvalField(item.loc);
      if (field) {
        setError(field, { type: 'server', message: item.msg });
      }
    }
  }, [evalJob.validationErrors, setError]);

  const onValidSubmit = async (values: EvaluationFormValues) => {
    const trimmedLimit = values.limit.trim();
    await evalJob.submitEvaluation({
      artifactId: values.artifactId,
      benchmark: values.benchmark.trim(),
      limit: trimmedLimit.length > 0 ? Number(trimmedLimit) : undefined,
    });
  };

  const isJobRunning =
    evalJob.activeJobId !== null &&
    !evalJob.stream.isComplete &&
    !evalJob.stream.isError &&
    evalJob.stream.status !== 'failed' &&
    evalJob.stream.status !== 'cancelled' &&
    evalJob.stream.status !== 'succeeded';

  const hasArtifacts =
    artifactsState.status === 'ready' && artifactsState.artifacts.length > 0;

  return (
    <section className="relative min-h-[calc(100vh-4rem)] overflow-hidden">
      <div className="quant-glass-blobs quant-glass-blobs--page" aria-hidden="true">
        <div className="quant-glass-blob -left-16 top-10 h-80 w-80 bg-glowSky opacity-30" />
        <div className="quant-glass-blob left-[30%] top-[38%] h-96 w-96 bg-glowEmerald opacity-25" />
        <div className="quant-glass-blob -right-12 top-16 h-80 w-80 bg-glowRose opacity-25" />
        <div className="quant-glass-blob bottom-10 right-[18%] h-80 w-80 bg-glowIndigo opacity-35" />
      </div>

      <div className="relative z-10 space-y-6">
        <header>
          <h1 className="text-balance text-2xl font-semibold tracking-tight text-ink">
            {t.evaluation.heading}
          </h1>
          <p className="mt-1 text-sm text-muted">{t.evaluation.subtitle}</p>
        </header>

        {artifactsState.status === 'loading' ? (
          <GlassPanel className="text-sm text-muted">{t.evaluation.loadingArtifacts}</GlassPanel>
        ) : null}

        {artifactsState.status === 'error' ? (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-3 rounded-[28px] border border-bannerErrorBorder bg-bannerErrorBg p-6 text-sm text-bannerErrorTitle"
          >
            <div className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
              <div className="space-y-0.5">
                <p className="font-medium text-ink">
                  {artifactsState.error?.message ?? t.evaluation.loadArtifactsError}
                </p>
                {artifactsState.error?.code ? (
                  <code translate="no" className="font-mono text-xs text-bannerErrorTitle">
                    {artifactsState.error.code}
                  </code>
                ) : null}
              </div>
            </div>
            <button
              type="button"
              onClick={() => void artifactsState.refresh()}
              className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t.common.retry}</span>
            </button>
          </div>
        ) : null}

        {artifactsState.status === 'ready' && !hasArtifacts ? (
          <GlassPanel className="space-y-3">
            <div className="space-y-1">
              <h2 className="text-[17px] font-semibold tracking-tight text-ink">
                {t.evaluation.emptyArtifactsTitle}
              </h2>
              <p className="text-xs text-muted">{t.evaluation.emptyArtifactsDescription}</p>
            </div>
            <Link
              to="/quantization"
              className="inline-flex items-center rounded-full bg-accent px-4 py-2 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {t.evaluation.goToQuantization}
            </Link>
          </GlassPanel>
        ) : null}

        {hasArtifacts ? (
          <>
            <div className="grid gap-6 lg:grid-cols-12">
              <div className="lg:col-span-5">
                <GlassPanel aria-labelledby="eval-run-heading" className="space-y-4">
                  <div>
                    <h2
                      id="eval-run-heading"
                      className="text-[17px] font-semibold tracking-tight text-ink"
                    >
                      {t.evaluation.runHeading}
                    </h2>
                    <p className="mt-0.5 text-xs text-muted">{t.evaluation.runSubtitle}</p>
                  </div>

                  <form
                    onSubmit={(event) => void handleSubmit(onValidSubmit)(event)}
                    noValidate
                    className="space-y-4"
                  >
                    <div className="min-w-0">
                      <label htmlFor="eval-artifact" className="block text-xs font-medium text-muted">
                        {t.evaluation.artifactLabel}
                      </label>
                      <select
                        id="eval-artifact"
                        aria-invalid={errors.artifactId ? 'true' : undefined}
                        className={cn(
                          GLASS_INSET_CLASS,
                          'mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                        )}
                        style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
                        {...register('artifactId')}
                      >
                        {artifactsState.artifacts.map((artifact) => (
                          <option key={artifact.id} value={artifact.id}>
                            {`${formatArtifactDisplayName(artifact.sourceModel, artifact.format, artifact.method, artifact.isFolder)} (${artifact.format})`}
                          </option>
                        ))}
                      </select>
                      {errors.artifactId ? (
                        <p className="mt-1.5 text-xs text-danger">{errors.artifactId.message}</p>
                      ) : null}
                    </div>

                    <div className="min-w-0">
                      <label htmlFor="eval-benchmark" className="block text-xs font-medium text-muted">
                        {t.evaluation.benchmarkLabel}
                      </label>
                      <input
                        id="eval-benchmark"
                        type="text"
                        autoComplete="off"
                        spellCheck={false}
                        placeholder={t.evaluation.benchmarkPlaceholder}
                        aria-invalid={errors.benchmark ? 'true' : undefined}
                        className={cn(
                          GLASS_INSET_CLASS,
                          'mt-1.5 w-full px-3.5 py-2.5 font-mono text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                        )}
                        {...register('benchmark')}
                      />
                      {errors.benchmark ? (
                        <p className="mt-1.5 text-xs text-danger">{errors.benchmark.message}</p>
                      ) : null}
                    </div>

                    <div className="min-w-0">
                      <div className="flex items-center justify-between gap-2">
                        <label htmlFor="eval-limit" className="block text-xs font-medium text-muted">
                          {t.evaluation.limitLabel}
                        </label>
                        <span className="text-[11px] text-faint">{t.evaluation.limitHint}</span>
                      </div>
                      <input
                        id="eval-limit"
                        type="number"
                        inputMode="numeric"
                        min={1}
                        step={1}
                        autoComplete="off"
                        placeholder={t.evaluation.limitPlaceholder}
                        aria-invalid={errors.limit ? 'true' : undefined}
                        className={cn(
                          GLASS_INSET_CLASS,
                          'mt-1.5 w-full px-3.5 py-2.5 font-mono text-xs tabular-nums text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                        )}
                        {...register('limit')}
                      />
                      {errors.limit ? (
                        <p className="mt-1.5 text-xs text-danger">{errors.limit.message}</p>
                      ) : null}
                    </div>

                    {evalJob.submitError ? (
                      <div
                        role="alert"
                        aria-live="polite"
                        className="flex items-start gap-2 rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg p-3.5 text-xs text-bannerErrorTitle"
                      >
                        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
                        <div className="min-w-0 space-y-1">
                          <p className="font-medium text-ink">{evalJob.submitError.message}</p>
                          {evalJob.submitError.code ? (
                            <p className="font-mono text-[11px] text-bannerErrorTitle">
                              {t.evaluation.errorCodeLabel}:{' '}
                              <code translate="no">{evalJob.submitError.code}</code>
                            </p>
                          ) : null}
                          {evalJob.submitError.serverMessage &&
                          evalJob.submitError.serverMessage !== evalJob.submitError.message ? (
                            <p className="break-words text-bannerErrorTitle">
                              {evalJob.submitError.serverMessage}
                            </p>
                          ) : null}
                        </div>
                      </div>
                    ) : null}

                    <button
                      type="submit"
                      disabled={evalJob.isSubmitting || isJobRunning}
                      className="inline-flex w-full items-center justify-center gap-2 rounded-[14px] bg-accent px-4 py-3 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      <Play className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>
                        {evalJob.isSubmitting
                          ? t.evaluation.submittingButton
                          : t.evaluation.submitButton}
                      </span>
                    </button>
                  </form>
                </GlassPanel>
              </div>

              <div className="space-y-4 lg:col-span-7">
                <JobProgressCard
                  jobId={evalJob.activeJobId}
                  status={evalJob.stream.status}
                  progress={evalJob.stream.progress}
                  message={evalJob.stream.message}
                  bytesPerSecond={evalJob.stream.bytesPerSecond}
                  etaSeconds={evalJob.stream.etaSeconds}
                  error={evalJob.stream.error}
                  isLoading={evalJob.stream.isLoading}
                  isComplete={evalJob.stream.isComplete}
                  isError={evalJob.stream.isError}
                  isEmpty={evalJob.stream.isEmpty}
                />

                {evalJob.stream.isError &&
                evalJob.stream.serverErrorMessage &&
                evalJob.stream.serverErrorMessage !== evalJob.stream.error?.message ? (
                  <div
                    role="alert"
                    className="rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg px-4 py-3 text-xs text-bannerErrorTitle"
                  >
                    <p className="break-words">{evalJob.stream.serverErrorMessage}</p>
                  </div>
                ) : null}

                {evalJob.stream.logs.length > 0 ? (
                  <GlassPanel className="space-y-2 p-5">
                    <div className="flex items-center gap-1.5 text-xs font-medium text-muted">
                      <Terminal className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
                      <span>{t.evaluation.logsHeading}</span>
                    </div>
                    <ol
                      className={cn(
                        GLASS_INSET_CLASS,
                        'max-h-56 space-y-1 overflow-y-auto p-3.5 font-mono text-xs text-ink/90',
                      )}
                    >
                      {evalJob.stream.logs.map((entry) => (
                        <li key={entry.seq} translate="no" className="break-words">
                          {entry.line}
                        </li>
                      ))}
                    </ol>
                  </GlassPanel>
                ) : null}
              </div>
            </div>

            <ComparisonPanel
              artifacts={artifactsState.artifacts}
              comparison={compareState.comparison}
              status={compareState.status}
              error={compareState.error}
              validationErrors={compareState.validationErrors}
              onCompare={compareState.runCompare}
            />
          </>
        ) : null}
      </div>
    </section>
  );
}
