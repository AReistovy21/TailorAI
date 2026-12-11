// Derived from LearnHarness components/delete-node-dialog.tsx (AGPL-3.0, Amos Blomqvist,
// github.com/amosblomqvist/learnharness); see NOTICE.md. Same confirm surface, but it
// removes the graph of one tag, or every graph when no tag is chosen.
import { useT } from '@/lib/i18n';

export function DeleteGraphDialog({
  busy,
  failure,
  tag,
  onClose,
  onConfirm,
}: {
  busy: boolean;
  tag: string | null;
  failure: string | null;
  onClose: () => void;
  onConfirm: () => void;
}) {
  const t = useT();
  const title = tag ? t.graph.confirmDeleteTagTitle.replace('{tag}', tag) : t.graph.confirmDeleteTitle;
  const body = tag ? t.graph.confirmDeleteTagBody : t.graph.confirmDeleteBody;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" onClick={busy ? undefined : onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        data-testid="delete-graph-dialog"
        onClick={(e) => e.stopPropagation()}
        className="w-[32rem] max-w-[calc(100vw-2rem)] rounded-xl border bg-card p-5 shadow-xl"
      >
        <h2 className="text-sm font-semibold text-destructive">{title}</h2>
        <p className="mt-2 text-sm text-muted-foreground">{body}</p>
        {failure ? (
          <div role="alert" className="mt-3 rounded-sm border border-border/60 px-3 py-2 text-xs text-foreground">
            {failure}
          </div>
        ) : null}
        <div className="mt-4 flex justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            disabled={busy}
            className="rounded-sm px-3 py-1.5 text-xs text-muted-foreground transition-colors hover:text-foreground disabled:opacity-40"
          >
            {t.graph.cancelDelete}
          </button>
          <button
            type="button"
            onClick={onConfirm}
            disabled={busy}
            className="rounded-sm border border-destructive/50 bg-destructive/10 px-3 py-1.5 text-xs text-destructive transition-colors hover:bg-destructive/20 disabled:opacity-40"
          >
            {busy ? t.graph.deletingButton : t.graph.confirmDeleteAction}
          </button>
        </div>
      </div>
    </div>
  );
}
