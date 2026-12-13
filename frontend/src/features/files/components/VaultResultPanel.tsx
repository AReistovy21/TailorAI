import { useT } from '@/lib/i18n';
import type { VaultResult } from '../api';

// Handwriting outcomes that need no attention; anything else is worth a line.
const QUIET_INK = new Set(['no_ink', 'ocr_done']);

/** Counts per key, most frequent first. */
function countBy<T>(items: T[], key: (item: T) => string): [string, number][] {
  const counts = new Map<string, number>();
  for (const item of items) counts.set(key(item), (counts.get(key(item)) ?? 0) + 1);
  return [...counts].sort((a, b) => b[1] - a[1]);
}

/** Result of a vault import: totals only, plus one line for skipped files and one for handwriting problems; aria-live so screen readers announce it. */
export function VaultResultPanel({ result }: { result: VaultResult }) {
  const t = useT();
  const v = t.files.vault;
  const inkText: Record<string, string> = v.ink;
  const reasons: Record<string, string> = v.reasons;
  const inkProblems = countBy(
    result.notes.filter((n) => !QUIET_INK.has(n.ink)),
    (n) => n.ink,
  );
  const skipped = countBy(result.skipped, (s) => s.reason);
  return (
    <div role="status" aria-live="polite" className="space-y-1 rounded-xl border bg-card/60 p-4 text-sm">
      <p className="font-medium">{v.summary.replace('{notes}', String(result.notes.length)).replace('{folders}', String(result.folders))}</p>
      {inkProblems.length > 0 ? (
        <p className="text-xs text-muted-foreground">{inkProblems.map(([ink, n]) => `${inkText[ink] ?? ink} (${n})`).join(' · ')}</p>
      ) : null}
      {skipped.length > 0 ? (
        <p className="text-xs text-muted-foreground">
          {v.skippedTitle}: {skipped.map(([reason, n]) => `${reasons[reason] ?? reason} (${n})`).join(' · ')}
        </p>
      ) : null}
    </div>
  );
}
