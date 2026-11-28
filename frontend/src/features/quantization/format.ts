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

export function formatDurationSeconds(
  seconds: number | null | undefined,
  t: TranslationDictionary = defaultDict,
): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds) || seconds < 0) {
    return t.common.notAvailableShort;
  }
  const rounded = Math.round(seconds);
  if (rounded < 60) {
    return `${rounded}s`;
  }
  const mins = Math.floor(rounded / 60);
  const rem = rounded % 60;
  return rem === 0 ? `${mins}m` : `${mins}m ${rem}s`;
}

export function shortModelName(modelId: string): string {
  const slashIdx = modelId.lastIndexOf('/');
  return slashIdx >= 0 && slashIdx + 1 < modelId.length ? modelId.slice(slashIdx + 1) : modelId;
}

export function resolveMethodLabel(method: string, label: string): string {
  const trimmed = label.trim();
  return trimmed.length > 0 ? trimmed : method;
}

export function formatArtifactDisplayName(
  sourceModel: string,
  format: string,
  method: string,
  isFolder = false,
): string {
  if (isFolder) {
    return `${shortModelName(sourceModel)}-${format}`;
  }
  return `${shortModelName(sourceModel)}-${format}.${method}`;
}

export function shortenHashCompact(
  hash: string | null | undefined,
  t: TranslationDictionary = defaultDict,
): string {
  if (!hash) {
    return t.common.unavailable;
  }
  if (hash.length <= 14) {
    return hash;
  }
  return `${hash.slice(0, 6)}…${hash.slice(-4)}`;
}
