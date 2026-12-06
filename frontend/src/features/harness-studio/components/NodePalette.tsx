import { useMemo, useState } from 'react';
import { useT } from '@/lib/i18n';
import { CORE_NODE_TYPES, type PluginNodeOptions } from '../graph';
import { providerVisual, typeVisual } from '../nodeVisuals';
import type { NodeType, Plugin } from '../schemas';
import { cn } from '@/lib/utils';

export interface NodePaletteProps {
  plugins: Plugin[];
  onAdd: (type: NodeType, plugin?: PluginNodeOptions) => void;
}

const ITEM =
  'inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/5 py-1 pl-1 pr-3 text-left text-xs text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent';

export function NodePalette({ plugins, onAdd }: NodePaletteProps) {
  const t = useT();
  const [search, setSearch] = useState('');
  const q = search.trim().toLowerCase();

  const core = useMemo(
    () => CORE_NODE_TYPES.filter((type) => t.studio.workspace.nodes[type].title.toLowerCase().includes(q)),
    [q, t.studio.workspace.nodes],
  );
  const groups = useMemo(
    () =>
      plugins
        .map((p) => ({ plugin: p, nodes: p.nodes.filter((n) => `${n.title} ${p.name}`.toLowerCase().includes(q)) }))
        .filter((g) => g.nodes.length > 0),
    [plugins, q],
  );

  return (
    <aside aria-label={t.studio.workspace.paletteTitle} className="quant-glass-panel flex flex-col gap-4 rounded-[28px] p-4">
      <h2 className="text-sm font-semibold text-ink">{t.studio.workspace.paletteTitle}</h2>
      <input
        type="search"
        aria-label={t.studio.workspace.searchLabel}
        placeholder={t.studio.workspace.searchPlaceholder}
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        className="quant-glass-inset w-full px-3 py-2 text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
      />
      <section aria-label={t.studio.workspace.coreHeading} className="space-y-2">
        <h3 className="text-[11px] font-medium uppercase tracking-wider text-muted">{t.studio.workspace.coreHeading}</h3>
        <div className="flex flex-wrap gap-1.5">
          {core.map((type) => {
            const visual = typeVisual(type);
            return (
              <button
                key={type}
                type="button"
                aria-label={`${t.studio.workspace.addPrefix} ${t.studio.workspace.nodes[type].title}`}
                onClick={() => onAdd(type)}
                className={ITEM}
              >
                <span aria-hidden="true" className={cn('flex h-5 min-w-5 items-center justify-center rounded-full px-1 text-[9px] font-bold', visual.tone)}>
                  {visual.initials}
                </span>
                <span aria-hidden="true">{t.studio.workspace.nodes[type].title}</span>
              </button>
            );
          })}
        </div>
      </section>
      <section aria-label={t.studio.workspace.pluginsHeading} className="space-y-2">
        <h3 className="text-[11px] font-medium text-muted">{t.studio.workspace.pluginsHeading}</h3>
        {groups.length === 0 ? <p className="text-xs text-faint">{search ? t.studio.workspace.noMatch : t.studio.workspace.pluginsEmpty}</p> : null}
        {groups.map(({ plugin, nodes }) => {
          const visual = providerVisual(plugin.pluginId);
          return (
            <div key={plugin.pluginId} className="space-y-1.5">
              <p className="text-[11px] text-faint">{plugin.name}</p>
              <div className="flex flex-wrap gap-1.5">
              {nodes.map((n) => (
                <button
                  key={n.id}
                  type="button"
                  aria-label={n.title}
                  onClick={() => onAdd('plugin', { pluginId: plugin.pluginId, tool: n.id, title: n.title })}
                  className={ITEM}
                >
                  <span aria-hidden="true" className={cn('flex h-5 min-w-5 items-center justify-center rounded-full px-1 text-[9px] font-bold', visual.tone)}>
                    {visual.initials}
                  </span>
                  <span aria-hidden="true">{n.title}</span>
                </button>
              ))}
              </div>
            </div>
          );
        })}
      </section>
    </aside>
  );
}
