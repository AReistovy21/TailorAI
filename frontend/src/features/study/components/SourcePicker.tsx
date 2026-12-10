import { useState } from 'react';
import { FileTree } from '@/components/ui/FileTree';
import { useT } from '@/lib/i18n';
import { filterSources, suggestFolder, type SourceItem } from '../lib';

const MAX = 10;

/** Multi-select tree over files and folders, scoped to the area folder unless "Mostra tutto" is on. `listOnly`: no search box and no suggestion. */
export function SourcePicker({ legend, items, areaPath, patterns, selected, onChange, disabled, listOnly = false }: { listOnly?: boolean; legend: string; items: SourceItem[]; areaPath: string; patterns: string[]; selected: string[]; onChange: (ids: string[]) => void; disabled: boolean }) {
  const t = useT();
  const [showAll, setShowAll] = useState(false);
  const [query, setQuery] = useState('');
  const scoped = filterSources(items, areaPath, showAll, listOnly ? '' : query);
  const strip = !showAll && areaPath ? areaPath.length + 1 : 0; // inside the area the paths start below it
  const visible = scoped.filter((i) => i.title.length > strip).map((i) => ({ ...i, title: i.title.slice(strip) }));
  const hint = listOnly ? null : suggestFolder(items, areaPath, patterns);
  const toggle = (id: string) => onChange(selected.includes(id) ? selected.filter((x) => x !== id) : selected.length >= MAX ? selected : [...selected, id]);

  return (
    <fieldset className="space-y-2">
      <legend className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{legend} <span className="tabular-nums normal-case">({selected.length}/{MAX})</span></legend>
      {hint && !selected.includes(hint.id) ? (
        <button type="button" disabled={disabled || selected.length >= MAX} onClick={() => toggle(hint.id)} className="rounded-full border px-3 py-1 text-xs hover:bg-accent focus-visible:outline focus-visible:outline-1 focus-visible:outline-ring disabled:opacity-50">
          {t.study.useSuggested.replace('{name}', hint.title.split('/').pop() ?? hint.title)}
        </button>
      ) : null}
      <div className="flex items-center gap-2">
        {listOnly ? null : <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t.study.sourceSearch} aria-label={`${legend}: ${t.study.sourceSearch}`} className="lh-input min-w-0 flex-1 rounded-lg border bg-background px-2 py-1 text-xs outline-none focus:ring-1 focus:ring-ring" />}
        <label className="flex shrink-0 items-center gap-1 text-xs text-muted-foreground">
          <input type="checkbox" checked={showAll} onChange={(e) => setShowAll(e.target.checked)} className="accent-[var(--primary)]" />
          {t.study.showAll}
        </label>
      </div>
      <div className="max-h-48 overflow-y-auto rounded-lg border">
        <FileTree items={visible} emptyText={t.study.sourcesEmpty} expandAll={query.trim() !== ''} selected={selected} onChange={onChange} max={MAX} disabled={disabled} />
      </div>
    </fieldset>
  );
}
