import type { BadgeVariant } from '@/components/ui/badge';
import { getLocale, type Language, mapDomainErrorMessage } from '@/lib/i18n';
import { it as defaultDict, type TranslationDictionary } from '@/lib/i18n/it';
import type { FamilyId, FitEstimate, FitVerdict } from './schemas';

const BYTES_PER_GIB = 1024 ** 3;
const BYTES_PER_MIB = 1024 ** 2;
const BYTES_PER_KIB = 1024;

function makeDecimalFormatter(language: Language) {
  return new Intl.NumberFormat(getLocale(language), {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  });
}

function makeIntegerFormatter(language: Language) {
  return new Intl.NumberFormat(getLocale(language), {
    maximumFractionDigits: 0,
  });
}

function makeDateFormatter(language: Language) {
  return new Intl.DateTimeFormat(getLocale(language), {
    dateStyle: 'medium',
  });
}

export function formatBytes(
  bytes: number | null | undefined,
  language: Language = 'it',
  t: TranslationDictionary = defaultDict,
): string {
  if (bytes === null || bytes === undefined) {
    return t.common.unavailable;
  }
  const decimalFormatter = makeDecimalFormatter(language);
  const integerFormatter = makeIntegerFormatter(language);

  if (bytes >= BYTES_PER_GIB) {
    return `${decimalFormatter.format(bytes / BYTES_PER_GIB)} GiB`;
  }
  if (bytes >= BYTES_PER_MIB) {
    return `${decimalFormatter.format(bytes / BYTES_PER_MIB)} MiB`;
  }
  if (bytes >= BYTES_PER_KIB) {
    return `${integerFormatter.format(Math.round(bytes / BYTES_PER_KIB))} KiB`;
  }
  return `${integerFormatter.format(bytes)} B`;
}

export function formatCount(value: number, language: Language = 'it'): string {
  return makeIntegerFormatter(language).format(value);
}

export function formatParameters(
  params: number | null | undefined,
  language: Language = 'it',
  t: TranslationDictionary = defaultDict,
): string {
  if (params === null || params === undefined) {
    return t.common.unavailable;
  }
  const decimalFormatter = makeDecimalFormatter(language);
  const integerFormatter = makeIntegerFormatter(language);

  if (params >= 1_000_000_000) {
    return `${decimalFormatter.format(params / 1_000_000_000)} B`;
  }
  if (params >= 1_000_000) {
    return `${decimalFormatter.format(params / 1_000_000)} M`;
  }
  return integerFormatter.format(params);
}

export function formatTokensPerSecond(
  tps: number | null | undefined,
  language: Language = 'it',
  t: TranslationDictionary = defaultDict,
): string {
  if (tps === null || tps === undefined) {
    return t.common.unavailable;
  }
  return `${makeDecimalFormatter(language).format(tps)} tok/s`;
}

export function formatDate(
  iso: string | null | undefined,
  language: Language = 'it',
  t: TranslationDictionary = defaultDict,
): string {
  if (!iso) {
    return t.common.unknownDate;
  }
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return t.common.unknownDate;
  }
  return makeDateFormatter(language).format(date);
}

export interface VerdictMeta {
  label: string;
  variant: BadgeVariant;
}

export function describeVerdict(
  verdict: FitVerdict,
  t: TranslationDictionary = defaultDict,
): VerdictMeta {
  switch (verdict) {
    case 'all_gpu':
      return { label: t.setup.verdicts.allGpuLabel, variant: 'success' };
    case 'hybrid':
      return { label: t.setup.verdicts.hybridLabel, variant: 'info' };
    case 'too_big':
      return { label: t.setup.verdicts.tooBigLabel, variant: 'danger' };
    case 'unknown':
      return { label: t.setup.verdicts.unknownLabel, variant: 'warning' };
  }
}

export function formatFitVerdictSummary(
  fit: FitEstimate,
  t: TranslationDictionary = defaultDict,
): string {
  switch (fit.verdict) {
    case 'all_gpu':
      return t.setup.verdicts.allGpuSummary;
    case 'hybrid':
      if (
        Number.isFinite(fit.gpuLayers) &&
        Number.isFinite(fit.totalLayers) &&
        fit.totalLayers > 0
      ) {
        return `${t.setup.verdicts.hybridLabel} · ${fit.gpuLayers} ${t.setup.verdicts.hybridSummaryOf} ${fit.totalLayers} ${t.setup.verdicts.hybridSummaryTail}`;
      }
      return `${t.setup.verdicts.hybridLabel} · ${t.setup.estimatedTag}`;
    case 'too_big':
      return t.setup.verdicts.tooBigSummary;
    case 'unknown':
      return t.setup.verdicts.unknownSummary;
  }
}

export function describeFamily(
  id: FamilyId,
  t: TranslationDictionary = defaultDict,
): string {
  return t.setup.families[id];
}

export function mapSetupErrorMessage(
  error: unknown,
  fallback: string,
  t: TranslationDictionary = defaultDict,
): string {
  return mapDomainErrorMessage(error, t, fallback);
}
