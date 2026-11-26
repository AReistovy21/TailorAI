import { formatBytes, shortenSha256 } from '@/features/machines/format';
import { getLocale, type Language } from '@/lib/i18n';
import { it as defaultDict, type TranslationDictionary } from '@/lib/i18n/it';

export { formatBytes, shortenSha256 };

export function formatTypicalDuration(
  seconds: number,
  t: TranslationDictionary = defaultDict,
): string {
  if (!Number.isFinite(seconds) || seconds <= 0) {
    return t.common.notAvailableShort;
  }
  if (seconds < 60) {
    return `~${Math.round(seconds)} ${t.quantization.durationSecondsUnit}`;
  }
  const minutes = Math.round(seconds / 60);
  return `~${minutes} ${t.quantization.durationMinutesUnit}`;
}

export function formatArtifactDate(
  iso: string | null | undefined,
  language: Language = 'it',
  t: TranslationDictionary = defaultDict,
): string {
  if (!iso) {
    return t.common.unknownDate;
  }
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) {
    return t.common.unknownDate;
  }
  return new Intl.DateTimeFormat(getLocale(language), {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(parsed);
}
