import { useEffect, useRef, useState } from 'react';
import { Button } from '@/components/ui/button';
import { FileTree } from '@/components/ui/FileTree';
import { ErrorLine } from '@/components/ui/page-kit';
import { useT } from '@/lib/i18n';

export interface PickItem {
  id: string;
  label: string;
}

/** A modal list of choices loaded on open (folders for a new area); `tree`: the labels are paths, shown as the shared file tree (md and pdf for a programme). */
export function PickerDialog({ title, emptyText, load, onPick, onClose, tree = false }: { tree?: boolean; title: string; emptyText: string; load: () => Promise<PickItem[]>; onPick: (id: string) => void; onClose: () => void }) {
  const t = useT();
  const [items, setItems] = useState<PickItem[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [reload, setReload] = useState(0);
  const titleRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => titleRef.current?.focus(), []);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);
  useEffect(() => {
    let live = true;
    setItems(null);
    setFailed(false);
    load().then((r) => live && setItems(r), () => live && setFailed(true));
    return () => {
      live = false;
    };
    // load is a fresh closure per render: only a retry reloads.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reload]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-background/80" onClick={onClose}>
      <div role="dialog" aria-modal="true" aria-labelledby="picker-title" onClick={(e) => e.stopPropagation()} className="w-[28rem] max-w-[calc(100vw-2rem)] rounded-xl border bg-card p-5 shadow-xl">
        <h2 id="picker-title" ref={titleRef} tabIndex={-1} className="text-sm font-semibold outline-none">
          {title}
        </h2>
        <div className="mt-3 max-h-72 overflow-y-auto">
          {failed ? (
            <ErrorLine message={t.study.loadError} retryLabel={t.common.retry} onRetry={() => setReload((n) => n + 1)} />
          ) : items === null ? (
            <p role="status" className="text-xs text-muted-foreground">{t.study.pickLoading}</p>
          ) : items.length === 0 ? (
            <p className="text-xs text-muted-foreground">{emptyText}</p>
          ) : tree ? (
            <FileTree items={items.map((i) => ({ id: i.id, title: i.label, isFolder: false }))} emptyText={emptyText} onPick={onPick} />
          ) : (
            <ul className="flex flex-col gap-1">
              {items.map((i) => (
                <li key={i.id}>
                  <Button variant="ghost" size="sm" className="w-full justify-start" onClick={() => onPick(i.id)}>
                    <span className="truncate">{i.label}</span>
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="mt-4 flex justify-end">
          <Button variant="ghost" size="sm" onClick={onClose}>{t.common.cancel}</Button>
        </div>
      </div>
    </div>
  );
}
