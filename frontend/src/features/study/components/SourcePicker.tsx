import { useState } from 'react';
import { File as FileIcon, Folder } from 'lucide-react';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { filterSources, suggestFolder, type SourceItem } from '../lib';

const MAX = 10;

/** Multi-select over files and folders, scoped to the area folder unless "Mostra tutto" is on. */
export function SourcePicker({ legend, items, areaPath, patterns, selected, onChange, disabled }: { legend: string; items: SourceItem[]; areaPath: string; patterns: string[]; selected: string[]; onChange: (ids: string[]) => void; disabled: boolean }) {
  const t = useT();
  const [showAll, setShowAll] = useState(false);
  const [query, setQuery] = useState('');
  const visible = filterSources(items, areaPath, showAll, query);
  const hint = suggestFolder(items, areaPath, patterns);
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
        <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t.study.sourceSearch} aria-label={`${legend}: ${t.study.sourceSearch}`} className="lh-input min-w-0 flex-1 rounded-lg border bg-background px-2 py-1 text-xs outline-none focus:ring-1 focus:ring-ring" />
        <label className="flex shrink-0 items-center gap-1 text-xs text-muted-foreground">
          <input type="checkbox" checked={showAll} onChange={(e) => setShowAll(e.target.checked)} className="accent-[var(--primary)]" />
          {t.study.showAll}
        </label>
      </div>
      <ul className="max-h-40 overflow-y-auto rounded-lg border">
        {visible.length === 0 ? <li className="px-2 py-1.5 text-xs text-muted-foreground">{t.study.sourcesEmpty}</li> : null}
        {visible.map((i) => {
          const checked = selected.includes(i.id);
          const Icon = i.isFolder ? Folder : FileIcon;
          return (
            <li key={i.id}>
              <label className={cn('flex cursor-pointer items-center gap-2 px-2 py-1 text-xs hover:bg-accent/50 has-[:focus-visible]:ring-1 has-[:focus-visible]:ring-ring', checked && 'bg-accent')}>
                <input type="checkbox" checked={checked} disabled={disabled || (!checked && selected.length >= MAX)} onChange={() => toggle(i.id)} className="size-3.5 accent-[var(--primary)]" />
                <Icon aria-hidden className="size-3.5 shrink-0 text-muted-foreground" />
                <span className="truncate">{i.title}</span>
              </label>
            </li>
          );
        })}
      </ul>
    </fieldset>
  );
}
