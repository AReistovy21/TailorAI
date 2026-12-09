// Derived from LearnHarness components/graph-view.tsx node card and graph-context-card.tsx
// (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import { X } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useT } from '@/lib/i18n';
import type { ChainRead, NodeDetail } from '../api';

export interface NodeCardProps {
  state: 'loading' | 'ready' | 'error';
  detail: NodeDetail | null;
  error: string | null;
  chains: ChainRead[];
  labels: Map<string, string>;
  onSelectNode: (id: string) => void;
  onClose: () => void;
}

export function NodeCard({ state, detail, error, chains, labels, onSelectNode, onClose }: NodeCardProps) {
  const t = useT();
  const mine = detail ? chains.filter((c) => detail.chainIds.includes(c.id)) : [];
  return (
    <aside
      aria-label={t.graph.panel.heading}
      data-testid="graph-node-card"
      className="absolute bottom-3 left-3 z-10 max-h-[calc(100%-1.5rem)] w-80 max-w-[calc(100%-1.5rem)] overflow-y-auto rounded-xl border bg-card p-4 text-left shadow-lg"
    >
      <button
        type="button"
        aria-label={t.graph.panel.closeAria}
        onClick={onClose}
        className="absolute right-2 top-2 rounded-md p-1 text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
      >
        <X className="size-4" aria-hidden="true" />
      </button>
      {state === 'loading' ? (
        <p role="status" className="text-xs text-muted-foreground">{t.graph.panel.loading}</p>
      ) : state === 'error' || !detail ? (
        <p role="alert" className="text-xs text-destructive">{error ?? t.graph.panel.loadError}</p>
      ) : (
        <div className="space-y-3 pr-5">
          <p className="text-sm font-medium text-foreground">{detail.text}</p>
          {detail.tags.length > 0 ? (
            <div className="flex flex-wrap gap-1">
              {detail.tags.map((tag) => (
                <span key={tag} className="rounded-full bg-muted px-1.5 text-[10px] text-muted-foreground">{tag}</span>
              ))}
            </div>
          ) : null}
          <div>
            <div className="text-xs text-muted-foreground">{t.graph.panel.quoteLabel}</div>
            <blockquote className="mt-1 border-l border-border pl-2 text-xs italic text-foreground/80">
              {detail.quote}
            </blockquote>
          </div>
          <div className="flex flex-col gap-1">
            <div className="text-xs text-muted-foreground">{t.graph.panel.sourcesLabel}</div>
            {detail.sources.length === 0 ? (
              <div className="text-xs text-muted-foreground">{t.graph.panel.noSources}</div>
            ) : (
              detail.sources.map((src) => (
                <Link
                  key={`${src.noteId}:${src.quote}`}
                  to={`/files?open=${src.noteId}`}
                  className="truncate rounded-md px-2 py-1.5 text-sm text-foreground transition-colors hover:bg-accent"
                >
                  {src.noteTitle}
                </Link>
              ))
            )}
          </div>
          <div className="flex flex-col gap-1">
            <div className="text-xs text-muted-foreground">{t.graph.panel.chainsLabel}</div>
            {mine.length === 0 ? (
              <div className="text-xs text-muted-foreground">{t.graph.noChains}</div>
            ) : (
              mine.map((c) => (
                <ChainLine key={c.id} chain={c} labels={labels} onSelectNode={onSelectNode} />
              ))
            )}
          </div>
        </div>
      )}
    </aside>
  );
}

/** One chain as `A ∧ B ⟹ C`: every proposition is a faint-outlined chip, as in the reference chain table. */
export function ChainLine({
  chain,
  labels,
  onSelectNode,
}: {
  chain: ChainRead;
  labels: Map<string, string>;
  onSelectNode: (id: string) => void;
}) {
  const t = useT();
  const chip = (id: string) => (
    <button
      key={id}
      type="button"
      onClick={() => onSelectNode(id)}
      className="max-w-48 truncate rounded-md border border-border/70 px-1.5 py-0.5 text-[11px] text-foreground transition-colors hover:bg-accent"
    >
      {labels.get(id) ?? id}
    </button>
  );
  return (
    <div data-testid="graph-chain-line" className="rounded-md border border-border/60 p-2">
      <div className="flex flex-wrap items-center gap-1">
        {chain.premiseIds.length === 0 ? (
          <span className="text-[11px] text-muted-foreground">{t.graph.noPremises}</span>
        ) : (
          chain.premiseIds.map((id, i) => (
            <span key={id} className="flex items-center gap-1">
              {i > 0 ? <span aria-hidden="true" className="text-muted-foreground">∧</span> : null}
              {chip(id)}
            </span>
          ))
        )}
        <span aria-label={t.graph.implies} className="text-muted-foreground">⟹</span>
        {chip(chain.conclusionId)}
      </div>
      {chain.justification ? (
        <p className="mt-1.5 text-[11px] text-muted-foreground">{chain.justification}</p>
      ) : null}
    </div>
  );
}
