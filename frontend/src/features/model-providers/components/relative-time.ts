import type { TranslationDictionary } from '@/lib/i18n/it';
import type { ModelProvider } from '../schemas';

export function formatCheckedAtRelative(
  isoDate: string | null,
  t: TranslationDictionary,
): string {
  if (!isoDate) {
    return t.settings.modelProviders.neverChecked;
  }
  const timestamp = Date.parse(isoDate);
  if (Number.isNaN(timestamp)) {
    return t.settings.modelProviders.neverChecked;
  }

  const diffMs = Math.max(0, Date.now() - timestamp);
  const diffMinutes = Math.floor(diffMs / 60_000);
  if (diffMinutes < 1) {
    return t.settings.modelProviders.checkedJustNow;
  }
  if (diffMinutes < 60) {
    return t.settings.modelProviders.checkedMinutesAgo.replace(
      '{count}',
      String(diffMinutes),
    );
  }
  const diffHours = Math.floor(diffMinutes / 60);
  if (diffHours < 24) {
    return t.settings.modelProviders.checkedHoursAgo.replace(
      '{count}',
      String(diffHours),
    );
  }
  const diffDays = Math.floor(diffHours / 24);
  return t.settings.modelProviders.checkedDaysAgo.replace('{count}', String(diffDays));
}

export function getLatestCheckedAt(providers: readonly ModelProvider[]): string | null {
  let latestIso: string | null = null;
  let latestMs = -Infinity;

  for (const provider of providers) {
    if (!provider.checkedAt) {
      continue;
    }
    const ms = Date.parse(provider.checkedAt);
    if (!Number.isNaN(ms) && ms > latestMs) {
      latestMs = ms;
      latestIso = provider.checkedAt;
    }
  }

  return latestIso;
}
