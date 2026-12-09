// Derived from LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness) components/sidebar.tsx (timeAgo); see NOTICE.md.
import type { TranslationDictionary } from '@/lib/i18n/it';

/** Compact "how long ago": just now, 5m ago, 3h ago, 2d ago, then an ISO date (YYYY-MM-DD, local). */
export function timeAgo(iso: string, t: TranslationDictionary, now = new Date()): string {
  const then = new Date(iso);
  const ms = now.getTime() - then.getTime();
  if (!Number.isFinite(ms)) return '';
  if (ms < 60_000) return t.tutor.justNow;
  const min = Math.floor(ms / 60_000);
  if (min < 60) return `${min}${t.tutor.minutesAgo}`;
  const h = Math.floor(min / 60);
  if (h < 24) return `${h}${t.tutor.hoursAgo}`;
  const d = Math.floor(h / 24);
  if (d < 7) return `${d}${t.tutor.daysAgo}`;
  const mm = String(then.getMonth() + 1).padStart(2, '0');
  const dd = String(then.getDate()).padStart(2, '0');
  return `${then.getFullYear()}-${mm}-${dd}`;
}
