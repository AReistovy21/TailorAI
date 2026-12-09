import { useState } from 'react';
import { File as FileIcon, Folder } from 'lucide-react';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { filterSources, suggestFolder, type SourceItem } from '../lib';

const MAX = 10;

/** `listOnly`: no search box and no suggestion; a folder row filters the list to its files (back with "All folders"). */
/** Multi-select over files and folders, scoped to the area folder unless "Mostra tutto" is on. */
export function SourcePicker({ legend, items, areaPath, patterns, selected, onChange, disabled, listOnly = false }: { listOnly?: boolean; legend: string; items: SourceItem[]; areaPath: string; patterns: string[]; selected: string[]; onChange: (ids: string[]) => void; disabled: boolean }) {
  const t = useT();
  const [showAll, setShowAll] = useState(false);
  const [query, setQuery] = useState('');
  const [folder, setFolder] = useState<SourceItem | null>(null);
  const scoped = filterSources(items, areaPath, showAll, listOnly ? '' : query);
  const visible = folder ? scoped.filter((i) => i.title.startsWith(`${folder.title}/`)) : scoped;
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
      {folder ? (
        <div className="flex items-center gap-2 text-xs">
          <button type="button" onClick={() => setFolder(null)} className="rounded-full border px-3 py-1 hover:bg-accent focus-visible:outline focus-visible:outline-1 focus-visible:outline-ring">
            {t.study.allFolders}
          </button>
          <label className="flex min-w-0 cursor-pointer items-center gap-2">
            <input type="checkbox" checked={selected.includes(folder.id)} disabled={disabled || (!selected.includes(folder.id) && selected.length >= MAX)} onChange={() => toggle(folder.id)} className="size-3.5 accent-[var(--primary)]" />
            <Folder aria-hidden className="size-3.5 shrink-0 text-muted-foreground" />
            <span className="truncate">{folder.title}</span>
          </label>
        </div>
      ) : null}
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
              {listOnly && i.isFolder ? (
                <button type="button" onClick={() => setFolder(i)} aria-label={`${t.study.filterByFolder}: ${i.title}`} className="px-2 pb-1 text-xs text-muted-foreground underline underline-offset-2 hover:text-foreground">
                  {t.study.filterByFolder}
                </button>
              ) : null}
            </li>
          );
        })}
      </ul>
    </fieldset>
  );
}
