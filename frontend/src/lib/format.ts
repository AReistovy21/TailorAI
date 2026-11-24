import { getLocale, type Language } from '@/lib/i18n';
import { it as defaultDict, type TranslationDictionary } from '@/lib/i18n/it';

const DECIMAL_KB = 1000;
const DECIMAL_MB = 1000 ** 2;
const DECIMAL_GB = 1000 ** 3;

export function formatSpeed(
  bytesPerSecond: number | null | undefined,
  language: Language = 'it',
): string | null {
  if (
    bytesPerSecond === null ||
    bytesPerSecond === undefined ||
    !Number.isFinite(bytesPerSecond) ||
    bytesPerSecond <= 0
  ) {
    return null;
  }

  const locale = getLocale(language);
  const decimalFormatter = new Intl.NumberFormat(locale, {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  });
  const integerFormatter = new Intl.NumberFormat(locale, {
    maximumFractionDigits: 0,
  });

  if (bytesPerSecond >= DECIMAL_GB) {
    return `${decimalFormatter.format(bytesPerSecond / DECIMAL_GB)} GB/s`;
  }
  if (bytesPerSecond >= DECIMAL_MB) {
    return `${decimalFormatter.format(bytesPerSecond / DECIMAL_MB)} MB/s`;
  }
  if (bytesPerSecond >= DECIMAL_KB) {
    return `${integerFormatter.format(Math.round(bytesPerSecond / DECIMAL_KB))} KB/s`;
  }
  return `${integerFormatter.format(Math.round(bytesPerSecond))} B/s`;
}

export function formatEta(
  etaSeconds: number | null | undefined,
  t: TranslationDictionary = defaultDict,
): string | null {
  if (
    etaSeconds === null ||
    etaSeconds === undefined ||
    !Number.isFinite(etaSeconds) ||
    etaSeconds <= 0
  ) {
    return null;
  }

  const totalSeconds = Math.round(etaSeconds);
  if (totalSeconds <= 0) {
    return null;
  }

  const { etaLeftSuffix, etaSecondsUnit, etaMinutesUnit, etaHoursUnit } = t.setup.download;

  if (totalSeconds < 60) {
    return `${totalSeconds} ${etaSecondsUnit} ${etaLeftSuffix}`;
  }

  if (totalSeconds < 3600) {
    const minutes = Math.floor(totalSeconds / 60);
    const seconds = totalSeconds % 60;
    if (seconds === 0) {
      return `${minutes} ${etaMinutesUnit} ${etaLeftSuffix}`;
    }
    return `${minutes} ${etaMinutesUnit} ${seconds} ${etaSecondsUnit} ${etaLeftSuffix}`;
  }

  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  if (minutes === 0) {
    return `${hours} ${etaHoursUnit} ${etaLeftSuffix}`;
  }
  return `${hours} ${etaHoursUnit} ${minutes} ${etaMinutesUnit} ${etaLeftSuffix}`;
}
