import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, GitCompare } from 'lucide-react';
import { useEffect, useMemo } from 'react';
import { useForm } from 'react-hook-form';
import { Badge } from '@/components/ui/badge';
import { GLASS_INSET_CLASS, GlassPanel } from '@/components/ui/GlassPanel';
import { StatusPill } from '@/components/ui/StatusPill';
import { formatArtifactDisplayName } from '@/features/quantization/format';
import type { Artifact } from '@/features/quantization/schemas';
import type { ValidationErrorItem } from '@/lib/http';
import { getLocale, type Language, useLanguage } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import {
  type CompareEvaluationsParams,
  type CompareFormValues,
  type CompareStatus,
  createCompareFormSchema,
  type EvaluationComparison,
  type EvaluationDomainError,
} from '../api';

export interface ComparisonPanelProps {
  artifacts: Artifact[];
  comparison: EvaluationComparison | null;
  status: CompareStatus;
  error: EvaluationDomainError | null;
  validationErrors: ValidationErrorItem[];
  onCompare: (params: CompareEvaluationsParams) => Promise<void>;
}

const KNOWN_COMPARE_FIELDS = new Set<keyof CompareFormValues>([
  'leftArtifactId',
  'rightArtifactId',
  'dataset',
]);

function mapServerCompareField(loc: Array<string | number>): keyof CompareFormValues | null {
  const leaf = String(loc[loc.length - 1] ?? '');
  return KNOWN_COMPARE_FIELDS.has(leaf as keyof CompareFormValues)
    ? (leaf as keyof CompareFormValues)
    : null;
}

function formatMetricNumber(value: number, language: Language, signed = false): string {
  const formatted = new Intl.NumberFormat(getLocale(language), {
    maximumFractionDigits: 4,
  }).format(value);
  return signed && value > 0 ? `+${formatted}` : formatted;
}

function formatRelativePercent(
  value: number | null,
  language: Language,
  fallback: string,
): string {
  if (value === null) {
    return fallback;
  }
  const formatted = new Intl.NumberFormat(getLocale(language), {
    style: 'percent',
    maximumFractionDigits: 2,
  }).format(value);
  return value > 0 ? `+${formatted}` : formatted;
}

function renderArtifactOptionLabel(artifact: Artifact): string {
  return `${formatArtifactDisplayName(artifact.sourceModel, artifact.format, artifact.method, artifact.isFolder)} (${artifact.format})`;
}

export function ComparisonPanel({
  artifacts,
  comparison,
  status,
  error,
  validationErrors,
  onCompare,
}: ComparisonPanelProps) {
  const { language, t } = useLanguage();
  const schema = useMemo(() => createCompareFormSchema(t), [t]);

  const defaultLeftId = artifacts[0]?.id ?? '';
  const defaultRightId = artifacts[1]?.id ?? artifacts[0]?.id ?? '';

  const {
    register,
    handleSubmit,
    getValues,
    setValue,
    setError,
    formState: { errors },
  } = useForm<CompareFormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      leftArtifactId: defaultLeftId,
      rightArtifactId: defaultRightId,
      dataset: '',
    },
  });

  useEffect(() => {
    const ids = new Set(artifacts.map((item) => item.id));
    if (!ids.has(getValues('leftArtifactId')) && defaultLeftId) {
      setValue('leftArtifactId', defaultLeftId, { shouldValidate: false });
    }
    if (!ids.has(getValues('rightArtifactId')) && defaultRightId) {
      setValue('rightArtifactId', defaultRightId, { shouldValidate: false });
    }
  }, [artifacts, defaultLeftId, defaultRightId, getValues, setValue]);

  useEffect(() => {
    for (const item of validationErrors) {
      const field = mapServerCompareField(item.loc);
      if (field) {
        setError(field, { type: 'server', message: item.msg });
      }
    }
  }, [validationErrors, setError]);

  const onValidSubmit = async (values: CompareFormValues) => {
    await onCompare({
      leftArtifactId: values.leftArtifactId,
      rightArtifactId: values.rightArtifactId,
      dataset: values.dataset.trim(),
    });
  };

  const isLoading = status === 'loading';
  const hasAnyComparisonData =
    comparison !== null &&
    (comparison.deltas.length > 0 ||
      comparison.onlyLeft.length > 0 ||
      comparison.onlyRight.length > 0);

  return (
    <GlassPanel id="eval-comparison-panel" aria-labelledby="eval-compare-heading" className="space-y-5">
      <div>
        <h2 id="eval-compare-heading" className="text-[17px] font-semibold tracking-tight text-ink">
          {t.evaluation.compare.heading}
        </h2>
        <p className="mt-0.5 text-xs text-muted">{t.evaluation.compare.subtitle}</p>
      </div>

      <form onSubmit={(event) => void handleSubmit(onValidSubmit)(event)} noValidate className="space-y-4">
        <div className="grid gap-3 md:grid-cols-3">
          <div className="min-w-0">
            <label htmlFor="eval-compare-left" className="block text-xs font-medium text-muted">
              {t.evaluation.compare.leftArtifactLabel}
            </label>
            <select
              id="eval-compare-left"
              aria-invalid={errors.leftArtifactId ? 'true' : undefined}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
              style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
              {...register('leftArtifactId')}
            >
              {artifacts.map((artifact) => (
                <option key={artifact.id} value={artifact.id}>
                  {renderArtifactOptionLabel(artifact)}
                </option>
              ))}
            </select>
            {errors.leftArtifactId ? (
              <p className="mt-1.5 text-xs text-danger">{errors.leftArtifactId.message}</p>
            ) : null}
          </div>

          <div className="min-w-0">
            <label htmlFor="eval-compare-right" className="block text-xs font-medium text-muted">
              {t.evaluation.compare.rightArtifactLabel}
            </label>
            <select
              id="eval-compare-right"
              aria-invalid={errors.rightArtifactId ? 'true' : undefined}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
              style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
              {...register('rightArtifactId')}
            >
              {artifacts.map((artifact) => (
                <option key={artifact.id} value={artifact.id}>
                  {renderArtifactOptionLabel(artifact)}
                </option>
              ))}
            </select>
            {errors.rightArtifactId ? (
              <p className="mt-1.5 text-xs text-danger">{errors.rightArtifactId.message}</p>
            ) : null}
          </div>

          <div className="min-w-0">
            <label htmlFor="eval-compare-dataset" className="block text-xs font-medium text-muted">
              {t.evaluation.compare.datasetLabel}
            </label>
            <input
              id="eval-compare-dataset"
              type="text"
              autoComplete="off"
              spellCheck={false}
              placeholder={t.evaluation.compare.datasetPlaceholder}
              aria-invalid={errors.dataset ? 'true' : undefined}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2.5 font-mono text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
              {...register('dataset')}
            />
            {errors.dataset ? (
              <p className="mt-1.5 text-xs text-danger">{errors.dataset.message}</p>
            ) : null}
          </div>
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={isLoading || artifacts.length === 0}
            className="inline-flex items-center justify-center gap-2 rounded-[14px] bg-accent px-5 py-2.5 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50"
          >
            <GitCompare className="h-3.5 w-3.5" aria-hidden="true" />
            <span>
              {isLoading ? t.evaluation.compare.comparingButton : t.evaluation.compare.submitButton}
            </span>
          </button>
        </div>
      </form>

      {status === 'error' && error ? (
        <div
          role="alert"
          aria-live="polite"
          className="flex items-start gap-2.5 rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg p-4 text-xs text-bannerErrorTitle"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
          <div className="min-w-0 space-y-1">
            <p className="font-medium text-ink">{error.message}</p>
            {error.code ? (
              <p className="font-mono text-[11px] text-bannerErrorTitle">
                {t.evaluation.errorCodeLabel}: <code translate="no">{error.code}</code>
              </p>
            ) : null}
            {error.serverMessage && error.serverMessage !== error.message ? (
              <p className="break-words text-bannerErrorTitle">{error.serverMessage}</p>
            ) : null}
          </div>
        </div>
      ) : null}

      {status === 'idle' ? (
        <div className={cn(GLASS_INSET_CLASS, 'px-4 py-3 text-xs text-muted')}>
          {t.evaluation.compare.idleHint}
        </div>
      ) : null}

      {status === 'loading' ? (
        <div role="status" className={cn(GLASS_INSET_CLASS, 'px-4 py-3 text-xs text-muted')}>
          {t.evaluation.compare.loading}
        </div>
      ) : null}

      {status === 'ready' && comparison !== null && !hasAnyComparisonData ? (
        <div className={cn(GLASS_INSET_CLASS, 'px-4 py-3 text-xs text-muted')}>
          {t.evaluation.compare.emptyComparison}
        </div>
      ) : null}

      {status === 'ready' && comparison !== null && hasAnyComparisonData ? (
        <div className="space-y-4">
          {comparison.deltas.length > 0 ? (
            <div className={cn(GLASS_INSET_CLASS, 'overflow-x-auto')}>
              <table className="w-full min-w-[640px] border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-white/10 text-[11px] font-medium text-faint">
                    <th scope="col" className="px-4 py-3">
                      {t.evaluation.compare.colKpi}
                    </th>
                    <th scope="col" className="px-4 py-3 text-right">
                      {t.evaluation.compare.colLeft}
                    </th>
                    <th scope="col" className="px-4 py-3 text-right">
                      {t.evaluation.compare.colRight}
                    </th>
                    <th scope="col" className="px-4 py-3 text-right">
                      {t.evaluation.compare.colDifference}
                    </th>
                    <th scope="col" className="px-4 py-3 text-right">
                      {t.evaluation.compare.colRelative}
                    </th>
                    <th scope="col" className="px-4 py-3">
                      {t.evaluation.compare.colOverlap}
                    </th>
                    <th scope="col" className="px-4 py-3">
                      {t.evaluation.compare.colWarnings}
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {comparison.deltas.map((delta) => (
                    <tr key={delta.kpiId} className="align-top">
                      <td className="px-4 py-3">
                        <span translate="no" className="font-mono font-semibold text-ink">
                          {delta.kpiId}
                        </span>
                        <span translate="no" className="ml-1.5 text-[11px] text-muted">
                          ({delta.unit})
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right font-mono tabular-nums text-ink">
                        {formatMetricNumber(delta.left, language)}
                      </td>
                      <td className="px-4 py-3 text-right font-mono tabular-nums text-ink">
                        {formatMetricNumber(delta.right, language)}
                      </td>
                      <td
                        className={cn(
                          'px-4 py-3 text-right font-mono tabular-nums font-medium',
                          delta.difference > 0
                            ? 'text-ok'
                            : delta.difference < 0
                              ? 'text-danger'
                              : 'text-ink',
                        )}
                      >
                        {formatMetricNumber(delta.difference, language, true)}
                      </td>
                      <td className="px-4 py-3 text-right font-mono tabular-nums text-muted">
                        {formatRelativePercent(
                          delta.relative,
                          language,
                          t.common.notAvailableShort,
                        )}
                      </td>
                      <td className="px-4 py-3">
                        {delta.intervalsOverlap === null ? (
                          <span className="font-mono text-muted">
                            {t.common.notAvailableShort}
                          </span>
                        ) : delta.intervalsOverlap ? (
                          <StatusPill tone="warning" label={t.evaluation.compare.overlapYes} />
                        ) : (
                          <StatusPill tone="success" label={t.evaluation.compare.overlapNo} />
                        )}
                      </td>
                      <td className="px-4 py-3">
                        {delta.warnings.length === 0 ? (
                          <span className="text-muted">{t.evaluation.compare.noWarnings}</span>
                        ) : (
                          <div className="flex flex-wrap gap-1.5">
                            {delta.warnings.map((warning) => (
                              <Badge key={warning} variant="warning">
                                {t.evaluation.compare.warningLabels[warning] ? (
                                  <>
                                    <span>{t.evaluation.compare.warningLabels[warning]}</span>
                                    <code translate="no" className="font-mono text-[10.5px]">
                                      {warning}
                                    </code>
                                  </>
                                ) : (
                                  <code translate="no" className="font-mono text-[10.5px]">
                                    {warning}
                                  </code>
                                )}
                              </Badge>
                            ))}
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}

          <div className="grid gap-3 md:grid-cols-2">
            <div className={cn(GLASS_INSET_CLASS, 'space-y-2 p-4')}>
              <h3 className="text-xs font-semibold text-ink">
                {t.evaluation.compare.onlyLeftHeading}
              </h3>
              {comparison.onlyLeft.length === 0 ? (
                <p className="text-xs text-muted">{t.evaluation.compare.onlySideEmpty}</p>
              ) : (
                <ul className="flex flex-wrap gap-1.5">
                  {comparison.onlyLeft.map((kpiId) => (
                    <li key={kpiId}>
                      <Badge variant="neutral">
                        <code translate="no" className="font-mono">
                          {kpiId}
                        </code>
                      </Badge>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className={cn(GLASS_INSET_CLASS, 'space-y-2 p-4')}>
              <h3 className="text-xs font-semibold text-ink">
                {t.evaluation.compare.onlyRightHeading}
              </h3>
              {comparison.onlyRight.length === 0 ? (
                <p className="text-xs text-muted">{t.evaluation.compare.onlySideEmpty}</p>
              ) : (
                <ul className="flex flex-wrap gap-1.5">
                  {comparison.onlyRight.map((kpiId) => (
                    <li key={kpiId}>
                      <Badge variant="neutral">
                        <code translate="no" className="font-mono">
                          {kpiId}
                        </code>
                      </Badge>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      ) : null}
    </GlassPanel>
  );
}
