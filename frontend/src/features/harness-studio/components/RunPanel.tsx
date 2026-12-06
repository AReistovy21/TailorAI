import { useT } from '@/lib/i18n';
import type { TranslationDictionary } from '@/lib/i18n/it';
import type { LogEntry, PendingApproval, RunView } from '../runEvents';
import type { RunStatus } from '../schemas';

export interface RunPanelProps {
  view: RunView;
  approval: PendingApproval | null;
  busy: boolean;
  error: string | null;
  onAnswer: (nodeId: string, approved: boolean) => void;
}

function entryText(entry: LogEntry, t: TranslationDictionary): string {
  const r = t.studio.run;
  switch (entry.type) {
    case 'run.started':
      return r.runStarted;
    case 'node.started':
      return r.nodeStarted;
    case 'node.completed':
      return r.nodeCompleted;
    case 'approval.required':
      return r.approvalTitle;
    case 'run.finished':
      return `${r.runFinished}: ${t.studio.workspace.runStatus[entry.text as RunStatus] ?? entry.text}`;
    default:
      return entry.text;
  }
}

export function RunPanel({ view, approval, busy, error, onAnswer }: RunPanelProps) {
  const t = useT();
  return (
    <aside aria-label={t.studio.run.title} className="quant-glass-panel flex min-h-0 flex-col gap-3 rounded-[28px] p-4">
      <h2 className="text-sm font-semibold text-ink">{t.studio.run.title}</h2>
      <ul aria-live="polite" className="min-h-0 flex-1 space-y-2 overflow-y-auto text-xs">
        {view.log.length === 0 ? <li className="text-faint">{t.studio.run.empty}</li> : null}
        {view.log.map((entry) => (
          <li key={entry.seq} className="quant-glass-inset break-words px-3 py-2 text-ink">
            {entry.nodeId ? <span className="mr-1.5 font-mono text-muted">{entry.nodeId}</span> : null}
            {entryText(entry, t)}
          </li>
        ))}
      </ul>
      {error ? (
        <p role="alert" className="text-xs text-danger">
          {error}
        </p>
      ) : null}
      {approval ? (
        <div role="group" aria-label={t.studio.run.approvalTitle} className="space-y-3 rounded-2xl border border-amber-400/50 bg-amber-400/10 p-3.5">
          <p className="text-xs font-semibold text-amber-300">{t.studio.run.approvalTitle}</p>
          {approval.kind === 'tool' ? (
            <>
              <p className="text-xs text-ink">
                {t.studio.run.toolText} <span className="font-mono">{approval.tool}</span> ({approval.plugin})
              </p>
              <pre className="max-h-32 overflow-auto whitespace-pre-wrap break-words font-mono text-[11px] text-muted">{JSON.stringify(approval.args, null, 2)}</pre>
            </>
          ) : (
            <p className="text-xs text-ink">
              {t.studio.run.humanText}
              {approval.title ? `: ${approval.title}` : ''}
            </p>
          )}
          <div className="flex gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => onAnswer(approval.nodeId, true)}
              className="rounded-control bg-emerald-400 px-4 py-1.5 text-xs font-semibold text-slate-950 hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
            >
              {t.studio.run.approve}
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => onAnswer(approval.nodeId, false)}
              className="rounded-control border border-white/20 bg-white/10 px-4 py-1.5 text-xs font-semibold text-ink hover:border-white/35 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
            >
              {t.studio.run.reject}
            </button>
          </div>
        </div>
      ) : null}
    </aside>
  );
}
