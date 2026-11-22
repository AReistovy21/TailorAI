import type { BadgeVariant } from '@/components/ui/badge';
import { getLocale, type Language } from '@/lib/i18n';
import { it as defaultDict, type TranslationDictionary } from '@/lib/i18n/it';
import type { BandwidthSource } from './schemas';

const BYTES_PER_GIB = 1024 ** 3;
const BYTES_PER_MIB = 1024 ** 2;
const BYTES_PER_KIB = 1024;
const MIB_PER_GIB = 1024;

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

export function shortenSha256(
  sha256: string | null | undefined,
  t: TranslationDictionary = defaultDict,
): string {
  if (!sha256) {
    return t.common.unavailable;
  }
  if (sha256.length <= 20) {
    return sha256;
  }
  return `${sha256.slice(0, 12)}…${sha256.slice(-8)}`;
}

export function formatMb(mb: number, language: Language = 'it'): string {
  if (mb >= MIB_PER_GIB) {
    return `${makeDecimalFormatter(language).format(mb / MIB_PER_GIB)} GiB`;
  }
  return `${makeIntegerFormatter(language).format(mb)} MiB`;
}

export function formatBandwidth(
  gbs: number | null | undefined,
  language: Language = 'it',
  t: TranslationDictionary = defaultDict,
): string {
  if (gbs === null || gbs === undefined) {
    return t.common.unavailable;
  }
  return `${makeDecimalFormatter(language).format(gbs)} GB/s`;
}

export interface BandwidthSourceMeta {
  label: string;
  variant: BadgeVariant;
}

export function describeBandwidthSource(
  source: BandwidthSource | null | undefined,
  t: TranslationDictionary = defaultDict,
): BandwidthSourceMeta {
  switch (source) {
    case 'measured':
      return { label: t.machines.bandwidthMeasured, variant: 'success' };
    case 'benchmark':
      return { label: t.machines.bandwidthBenchmark, variant: 'info' };
    case 'lookup':
      return { label: t.machines.bandwidthLookup, variant: 'warning' };
    default:
      return { label: t.common.unavailable, variant: 'neutral' };
  }
}
