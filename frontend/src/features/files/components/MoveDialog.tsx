import { ArrowUp, Folder } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Button } from '@/components/ui/button';
import { ErrorLine } from '@/components/ui/page-kit';
import { useT } from '@/lib/i18n';
import { getFile, listFiles, moveFile, type FileRead } from '../api';
import { fileErrorMessage } from '../errors';

/** Pick a destination folder (browse by descending), then move. Folders only; first 100 per level. */
export function MoveDialog({ entry, onClose, onMoved }: { entry: FileRead; onClose: () => void; onMoved: () => void }) {
  const t = useT();
  const [folder, setFolder] = useState<FileRead | null>(null);
  const [folders, setFolders] = useState<FileRead[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [reload, setReload] = useState(0);
  const titleRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => titleRef.current?.focus(), []);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && !busy && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [busy, onClose]);

  useEffect(() => {
    let live = true;
    setFolders(null);
    setError(null);
    listFiles(folder?.id ?? null, 100, 0)
      .then((page) => live && setFolders(page.items.filter((f) => f.kind === 'folder' && f.id !== entry.id)))
      .catch((e: unknown) => live && setError(fileErrorMessage(e, t, t.files.loadError)));
    return () => {
      live = false;
    };
  }, [folder, entry.id, t, reload]);

  const goUp = async () => {
    if (!folder) return;
    try {
      setFolder(folder.parentId ? await getFile(folder.parentId) : null);
    } catch (e) {
      setError(fileErrorMessage(e, t, t.files.loadError));
    }
  };

  const confirm = async () => {
    setBusy(true);
    try {
      await moveFile(entry.id, folder?.id ?? null);
      onMoved();
    } catch (e) {
      setError(fileErrorMessage(e, t, t.files.actionError));
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-background/80" onClick={() => !busy && onClose()}>
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="move-dialog-title"
        onClick={(e) => e.stopPropagation()}
        className="w-[28rem] max-w-[calc(100vw-2rem)] rounded-xl border bg-card p-5 shadow-xl"
      >
        <h2 id="move-dialog-title" ref={titleRef} tabIndex={-1} className="text-sm font-semibold outline-none">
          {t.files.moveTitle}
        </h2>
        <p className="mt-1 truncate text-xs text-muted-foreground">
          {entry.name} → {folder ? folder.relPath : t.files.rootLabel}
        </p>
        <div className="mt-3 max-h-64 overflow-y-auto">
          {error ? (
            <ErrorLine message={error} retryLabel={t.common.retry} onRetry={() => setReload((n) => n + 1)} />
          ) : folders === null ? (
            <p role="status" className="text-xs text-muted-foreground">{t.files.loading}</p>
          ) : (
            <ul className="flex flex-col gap-1">
              {folder ? (
                <li>
                  <Button variant="ghost" size="sm" onClick={() => void goUp()}>
                    <ArrowUp /> {t.files.moveUp}
                  </Button>
                </li>
              ) : null}
              {folders.length === 0 ? <li className="px-2 text-xs text-muted-foreground">{t.files.moveNoFolders}</li> : null}
              {folders.map((f) => (
                <li key={f.id}>
                  <Button variant="ghost" size="sm" onClick={() => setFolder(f)}>
                    <Folder aria-hidden /> {f.name}
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="ghost" size="sm" disabled={busy} onClick={onClose}>
            {t.common.cancel}
          </Button>
          <Button size="sm" disabled={busy || folder?.id === entry.parentId || (!folder && entry.parentId === null)} onClick={() => void confirm()}>
            {t.files.moveHere}
          </Button>
        </div>
      </div>
    </div>
  );
}
