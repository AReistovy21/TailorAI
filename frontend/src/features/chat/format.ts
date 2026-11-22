import type { BadgeVariant } from '@/components/ui/badge';
import { getLocale, type Language, mapDomainErrorMessage, mapErrorCodeMessage } from '@/lib/i18n';
import { it as defaultDict, type TranslationDictionary } from '@/lib/i18n/it';
import type { FitVerdict } from './schemas';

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

export function describeFitVerdict(
  verdict: FitVerdict,
  t: TranslationDictionary = defaultDict,
): {
  label: string;
  variant: BadgeVariant;
} {
  switch (verdict) {
    case 'all_gpu':
      return { label: t.chat.verdicts.allGpu, variant: 'success' };
    case 'hybrid':
      return { label: t.chat.verdicts.hybrid, variant: 'info' };
    case 'too_big':
      return { label: t.chat.verdicts.tooBig, variant: 'danger' };
    case 'unknown':
      return { label: t.chat.verdicts.unknown, variant: 'warning' };
  }
}

export function mapChatErrorMessage(
  error: unknown,
  fallback: string,
  t: TranslationDictionary = defaultDict,
): string {
  return mapDomainErrorMessage(error, t, fallback);
}

export function mapStreamErrorMessage(
  code: string | null,
  t: TranslationDictionary = defaultDict,
): string {
  return mapErrorCodeMessage(code, t, t.errors.codes.generation_failed);
}
