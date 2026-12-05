import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, Plus, RefreshCw } from 'lucide-react';
import { useEffect, useMemo } from 'react';
import { useForm } from 'react-hook-form';
import { Badge } from '@/components/ui/badge';
import { GLASS_INSET_CLASS, GlassPanel } from '@/components/ui/GlassPanel';
import { getLocale, useLanguage } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import type { LayersDomainError } from '../api';
import { getLayersCopy } from '../i18n';
import {
  CALIBRATION_PROFILES,
  type CalibrationSet,
  type CalibrationSetCreate,
  type CalibrationSetFormValues,
  createCalibrationSetFormSchema,
} from '../schemas';
import type { ValidationErrorItem } from '@/lib/http';

export interface CalibrationSetsPanelProps {
  sets: CalibrationSet[];
  total: number;
  offset: number;
  pageSize: number;
  status: 'loading' | 'ready' | 'error';
  isRefreshing: boolean;
  loadError: LayersDomainError | null;
  isCreating: boolean;
  createError: LayersDomainError | null;
  validationErrors: ValidationErrorItem[];
  onPageChange: (nextOffset: number) => void;
  onRefresh: () => Promise<void>;
  onCreate: (input: CalibrationSetCreate) => Promise<CalibrationSet | null>;
}

const KNOWN_FIELDS = new Set<keyof CalibrationSetFormValues>(['profile', 'domainShare']);

function mapServerField(loc: Array<string | number>): keyof CalibrationSetFormValues | null {
  const leaf = String(loc[loc.length - 1] ?? '');
  return KNOWN_FIELDS.has(leaf as keyof CalibrationSetFormValues)
    ? (leaf as keyof CalibrationSetFormValues)
    : null;
}

function formatDate(iso: string, locale: string, fallback: string): string {
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) {
    return fallback;
  }
  return new Intl.DateTimeFormat(locale, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(parsed);
}

function shortenSha(sha: string): string {
  if (sha.length <= 14) {
    return sha;
  }
  return `${sha.slice(0, 6)}…${sha.slice(-4)}`;
}

export function CalibrationSetsPanel({
  sets,
  total,
  offset,
  pageSize,
  status,
  isRefreshing,
  loadError,
  isCreating,
  createError,
  validationErrors,
  onPageChange,
  onRefresh,
  onCreate,
}: CalibrationSetsPanelProps) {
  const { language } = useLanguage();
  const copy = useMemo(() => getLayersCopy(language), [language]);
  const locale = getLocale(language);
  const schema = useMemo(() => createCalibrationSetFormSchema(copy), [copy]);

  const {
    register,
    handleSubmit,
    watch,
    setError,
    formState: { errors },
  } = useForm<CalibrationSetFormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      profile: 'programmer',
      domainShare: '0.7',
    },
  });

  useEffect(() => {
    for (const item of validationErrors) {
      const field = mapServerField(item.loc);
      if (field) {
        setError(field, { type: 'server', message: item.msg });
      }
    }
  }, [validationErrors, setError]);

  const domainShareRaw = watch('domainShare');
  const parsedShare = Number(domainShareRaw);
  const sharePreviewPercent =
    Number.isFinite(parsedShare) && parsedShare >= 0 && parsedShare <= 1
      ? Math.round(parsedShare * 100)
      : null;

  const onValidSubmit = async (values: CalibrationSetFormValues) => {
    const trimmed = values.domainShare.trim();
    await onCreate({
      profile: values.profile,
      domainShare: trimmed.length > 0 ? Number(trimmed) : undefined,
    });
  };

  const rangeStart = offset + 1;
  const rangeEnd = Math.min(offset + sets.length, total);

  return (
    <GlassPanel aria-labelledby="layers-cal-heading" className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="layers-cal-heading" className="text-[17px] font-semibold tracking-tight text-ink">
            {copy.calibration.heading}
          </h2>
          <p className="mt-0.5 text-xs text-muted">{copy.calibration.subtitle}</p>
        </div>
        <button
          type="button"
          disabled={status === 'loading' || isRefreshing}
          onClick={() => void onRefresh()}
          className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
        >
          <RefreshCw
            className={cn('h-3.5 w-3.5', isRefreshing && 'motion-safe:animate-spin')}
            aria-hidden="true"
          />
          <span>{copy.refresh}</span>
        </button>
      </div>

      <form
        onSubmit={(event) => void handleSubmit(onValidSubmit)(event)}
        noValidate
        className={cn(GLASS_INSET_CLASS, 'space-y-4 p-4')}
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-xs font-semibold text-ink">{copy.calibration.createHeading}</h3>
          {sharePreviewPercent !== null ? (
            <span className="font-mono text-[11px] tabular-nums text-muted">
              {copy.calibration.domainSharePreview}: {sharePreviewPercent}% /{' '}
              {100 - sharePreviewPercent}%
            </span>
          ) : null}
        </div>

        <div className="grid gap-3 md:grid-cols-3 md:items-end">
          <div className="min-w-0">
            <label htmlFor="cal-profile" className="block text-xs font-medium text-muted">
              {copy.calibration.profileLabel}
            </label>
            <select
              id="cal-profile"
              aria-invalid={errors.profile ? 'true' : undefined}
              className="mt-1.5 w-full rounded-[10px] border border-border bg-page px-3 py-2 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
              {...register('profile')}
            >
              {CALIBRATION_PROFILES.map((profile) => (
                <option key={profile} value={profile}>
                  {copy.calibration.profiles[profile]}
                </option>
              ))}
            </select>
            {errors.profile ? (
              <p className="mt-1 text-xs text-danger">{errors.profile.message}</p>
            ) : null}
          </div>

          <div className="min-w-0">
            <label htmlFor="cal-domain-share" className="block text-xs font-medium text-muted">
              {copy.calibration.domainShareLabel}
            </label>
            <input
              id="cal-domain-share"
              type="text"
              inputMode="decimal"
              autoComplete="off"
              placeholder={copy.calibration.domainSharePlaceholder}
              aria-invalid={errors.domainShare ? 'true' : undefined}
              className="mt-1.5 w-full rounded-[10px] border border-border bg-page px-3 py-2 font-mono text-xs tabular-nums text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              {...register('domainShare')}
            />
            {errors.domainShare ? (
              <p className="mt-1 text-xs text-danger">{errors.domainShare.message}</p>
            ) : null}
          </div>

          <div className="flex md:justify-end">
            <button
              type="submit"
              disabled={isCreating}
              className="inline-flex w-full items-center justify-center gap-2 rounded-[12px] bg-accent px-4 py-2 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50 md:w-auto"
            >
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              <span>
                {isCreating ? copy.calibration.creatingButton : copy.calibration.createButton}
              </span>
            </button>
          </div>
        </div>

        {createError ? (
          <div
            role="alert"
            aria-live="polite"
            className="flex items-start gap-2 rounded-[12px] border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-2.5 text-xs text-bannerErrorTitle"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <div className="min-w-0 space-y-0.5">
              <p className="font-medium text-ink">{createError.message}</p>
              {createError.code ? (
                <p className="font-mono text-[11px] text-bannerErrorTitle">
                  {copy.errorCodeLabel}: <code translate="no">{createError.code}</code>
                </p>
              ) : null}
            </div>
          </div>
        ) : null}
      </form>

      {status === 'loading' ? (
        <div role="status" className={cn(GLASS_INSET_CLASS, 'p-4 text-xs text-muted')}>
          {copy.calibration.loadingList}
        </div>
      ) : null}

      {status === 'error' && loadError ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg p-4 text-xs text-bannerErrorTitle"
        >
          <div className="flex items-start gap-2">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <div className="space-y-0.5">
              <p className="font-medium text-ink">{loadError.message}</p>
              {loadError.code ? (
                <code translate="no" className="font-mono text-[11px] text-bannerErrorTitle">
                  {loadError.code}
                </code>
              ) : null}
            </div>
          </div>
          <button
            type="button"
            onClick={() => void onRefresh()}
            className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{copy.retry}</span>
          </button>
        </div>
      ) : null}

      {status === 'ready' && sets.length === 0 ? (
        <div className={cn(GLASS_INSET_CLASS, 'space-y-1 p-4')}>
          <p className="text-sm font-semibold text-ink">{copy.calibration.emptyTitle}</p>
          <p className="text-xs text-muted">{copy.calibration.emptyDescription}</p>
        </div>
      ) : null}

      {status === 'ready' && sets.length > 0 ? (
        <>
          <div className={cn(GLASS_INSET_CLASS, 'overflow-x-auto')}>
            <table className="w-full min-w-[600px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-white/10 text-[11px] font-medium text-faint">
                  <th scope="col" className="px-4 py-2.5">
                    {copy.calibration.colName}
                  </th>
                  <th scope="col" className="px-4 py-2.5">
                    {copy.calibration.colProfile}
                  </th>
                  <th scope="col" className="px-4 py-2.5 text-right">
                    {copy.calibration.colDomainShare}
                  </th>
                  <th scope="col" className="px-4 py-2.5">
                    {copy.calibration.colSha256}
                  </th>
                  <th scope="col" className="px-4 py-2.5 text-right">
                    {copy.calibration.colCreated}
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {sets.map((item) => (
                  <tr key={item.id}>
                    <td className="px-4 py-2.5 font-mono font-medium text-ink" translate="no">
                      {item.name}
                    </td>
                    <td className="px-4 py-2.5">
                      <Badge variant="info">{copy.calibration.profiles[item.profile]}</Badge>
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums text-ink">
                      {new Intl.NumberFormat(locale, {
                        style: 'percent',
                        maximumFractionDigits: 0,
                      }).format(item.domainShare)}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-muted">
                      <code translate="no" title={item.sha256}>
                        {shortenSha(item.sha256)}
                      </code>
                    </td>
                    <td className="px-4 py-2.5 text-right tabular-nums text-muted">
                      {formatDate(item.createdAt, locale, copy.unknownDate)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {total > pageSize ? (
            <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-muted">
              <span className="font-mono tabular-nums">
                {rangeStart}–{rangeEnd} {copy.paginationRangeOf} {total}
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={offset === 0}
                  onClick={() => onPageChange(Math.max(0, offset - pageSize))}
                  className="rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-45"
                >
                  {copy.previousPage}
                </button>
                <button
                  type="button"
                  disabled={offset + sets.length >= total}
                  onClick={() => onPageChange(offset + pageSize)}
                  className="rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-45"
                >
                  {copy.nextPage}
                </button>
              </div>
            </div>
          ) : null}
        </>
      ) : null}
    </GlassPanel>
  );
}
