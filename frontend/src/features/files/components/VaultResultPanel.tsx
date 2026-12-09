import { useT } from '@/lib/i18n';
import type { VaultResult } from '../api';

/** Result of a vault import; aria-live so screen readers announce it. */
export function VaultResultPanel({ result }: { result: VaultResult }) {
  const t = useT();
  const v = t.files.vault;
  const inkText: Record<string, string> = v.ink;
  const reasons: Record<string, string> = v.reasons;
  return (
    <div role="status" aria-live="polite" className="space-y-2 rounded-xl border bg-card/60 p-4 text-sm">
      <p className="font-medium">{v.summary.replace('{notes}', String(result.notes.length)).replace('{folders}', String(result.folders))}</p>
      {result.notes.length > 0 ? (
        <ul className="space-y-1 text-xs text-muted-foreground">
          {result.notes.map((n) => (
            <li key={n.id}>{n.path}: {inkText[n.ink] ?? n.ink}</li>
          ))}
        </ul>
      ) : null}
      {result.skipped.length > 0 ? (
        <>
          <p className="font-medium">{v.skippedTitle}</p>
          <ul className="space-y-1 text-xs text-muted-foreground">
            {result.skipped.map((s) => (
              <li key={`${s.path}:${s.reason}`}>{s.path}: {reasons[s.reason] ?? s.reason}</li>
            ))}
          </ul>
        </>
      ) : null}
    </div>
  );
}
