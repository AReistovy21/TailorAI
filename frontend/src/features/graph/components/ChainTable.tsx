// Derived from LearnHarness components/chain-table.tsx (AGPL-3.0, Amos Blomqvist,
// github.com/amosblomqvist/learnharness); see NOTICE.md. Simplified: no clusters, sorting
// or multi-select, because our backend has none of them; search and the chain lines stay.
import { useMemo, useState } from 'react';
import { Search, X } from 'lucide-react';
import { useT } from '@/lib/i18n';
import type { ChainRead, NodeRead } from '../api';
import { ChainLine } from './NodeCard';

export function filterChains(
  chains: ChainRead[],
  labels: Map<string, string>,
  query: string,
): ChainRead[] {
  const q = query.trim().toLowerCase();
  if (!q) return chains;
  return chains.filter((c) =>
    [...c.premiseIds, c.conclusionId]
      .map((id) => labels.get(id) ?? '')
      .concat(c.justification)
      .some((s) => s.toLowerCase().includes(q)),
  );
}

export function ChainTable({
  nodes,
  chains,
  onSelectNode,
  onClose,
}: {
  nodes: NodeRead[];
  chains: ChainRead[];
  onSelectNode: (id: string) => void;
  onClose: () => void;
}) {
  const t = useT();
  const [query, setQuery] = useState('');
  const labels = useMemo(() => new Map(nodes.map((n) => [n.id, n.text])), [nodes]);
  const shownChains = useMemo(() => filterChains(chains, labels, query), [chains, labels, query]);
  const shownNodes = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? nodes.filter((n) => n.text.toLowerCase().includes(q)) : nodes;
  }, [nodes, query]);

  const pick = (id: string) => {
    onSelectNode(id);
    onClose();
  };

  return (
    <div
      role="dialog"
      aria-label={t.graph.chainsTitle}
      data-testid="graph-chain-table"
      className="absolute inset-0 z-30 flex flex-col bg-background/90 backdrop-blur"
    >
      <div className="flex h-12 shrink-0 items-center gap-3 border-b border-border px-4">
        <h2 className="text-sm font-semibold text-foreground">{t.graph.chainsTitle}</h2>
        <span className="text-xs tabular-nums text-muted-foreground">
          {chains.length} {t.graph.countChains} · {nodes.length} {t.graph.countNodes}
        </span>
        <div className="relative ml-auto w-56">
          <Search className="absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t.graph.searchPlaceholder}
            aria-label={t.graph.searchPlaceholder}
            className="h-7 w-full rounded-lg border bg-background pl-8 text-xs outline-none placeholder:text-muted-foreground focus:border-ring"
          />
        </div>
        <button
          type="button"
          aria-label={t.graph.chainsClose}
          onClick={onClose}
          className="rounded-md p-1.5 text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
        >
          <X className="size-4" aria-hidden="true" />
        </button>
      </div>
      <div className="min-h-0 flex-1 space-y-6 overflow-y-auto p-4">
        <section className="space-y-2">
          {shownChains.length === 0 ? (
            <p className="text-xs text-muted-foreground">{t.graph.noChains}</p>
          ) : (
            shownChains.map((c) => (
              <ChainLine key={c.id} chain={c} labels={labels} onSelectNode={pick} />
            ))
          )}
        </section>
        <section className="space-y-1">
          <h3 className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
            {t.graph.propositionsHeading}
          </h3>
          {shownNodes.length === 0 ? (
            <p className="text-xs text-muted-foreground">{t.graph.noMatch}</p>
          ) : (
            shownNodes.map((n) => (
              <button
                key={n.id}
                type="button"
                onClick={() => pick(n.id)}
                className="block w-full truncate rounded-md px-2 py-1.5 text-left text-sm text-foreground transition-colors hover:bg-accent"
              >
                {n.text}
              </button>
            ))
          )}
        </section>
      </div>
    </div>
  );
}
