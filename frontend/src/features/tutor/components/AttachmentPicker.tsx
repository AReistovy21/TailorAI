// Dialog to choose md/pdf files and folders of the user's Files as extra research sources.
import { useEffect, useRef, useState } from 'react';
import { ArrowUp, FileText, Folder, Upload } from 'lucide-react';
import { createDocument, getFile, listFiles, uploadPdf, type FileRead } from '@/features/files/api';
import { useT } from '@/lib/i18n';
import type { ResearchAttachment } from '../api';
import { MAX_ATTACHMENTS, fromEntry, isSelectable, toggleSelection } from '../lib/attachments';

const BTN = 'rounded-md border px-3 py-1.5 text-xs hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50';
const fill = (template: string, values: Record<string, string | number>) => template.replace(/\{(\w+)\}/g, (_, k: string) => String(values[k] ?? ''));

interface Props {
  initial: ResearchAttachment[];
  onConfirm: (list: ResearchAttachment[]) => void;
  onClose: () => void;
}

export function AttachmentPicker({ initial, onConfirm, onClose }: Props) {
  const t = useT();
  const dialogRef = useRef<HTMLDivElement>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const [folder, setFolder] = useState<FileRead | null>(null);
  const [items, setItems] = useState<FileRead[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState('');
  const [selected, setSelected] = useState<ResearchAttachment[]>(initial);
  const [uploading, setUploading] = useState(false);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null;
    dialogRef.current?.focus();
    return () => opener?.focus();
  }, []);

  useEffect(() => {
    let live = true;
    setItems(null);
    setError(null);
    listFiles(folder?.id ?? null, 100, 0).then(
      (page) => live && setItems(page.items.filter(isSelectable)),
      () => live && setError(t.tutor.attLoadError),
    );
    return () => {
      live = false;
    };
  }, [folder, reload, t]);

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape') {
      e.stopPropagation(); // the side panel behind also closes on Escape
      onClose();
      return;
    }
    if (e.key !== 'Tab') return;
    const nodes = dialogRef.current?.querySelectorAll<HTMLElement>('button:not([disabled]), input:not([disabled]), [tabindex="0"]');
    if (!nodes || nodes.length === 0) return;
    const first = nodes[0];
    const last = nodes[nodes.length - 1];
    if (e.shiftKey && (document.activeElement === first || document.activeElement === dialogRef.current)) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  };

  const goUp = async () => {
    if (!folder) return;
    try {
      setFolder(folder.parentId ? await getFile(folder.parentId) : null);
    } catch {
      setError(t.tutor.attLoadError);
    }
  };

  const upload = async (file: File) => {
    setUploading(true);
    setError(null);
    try {
      const lower = file.name.toLowerCase();
      const parent = folder?.id ?? null;
      let created: FileRead;
      if (lower.endsWith('.pdf')) created = await uploadPdf(parent, file);
      else if (lower.endsWith('.md')) created = await createDocument(parent, file.name.replace(/\.md$/i, ''), await file.text());
      else throw new Error('unsupported');
      setSelected((cur) => toggleSelection(cur.filter((a) => a.entryId !== created.id), fromEntry(created)));
      setReload((n) => n + 1);
    } catch {
      setError(t.tutor.attUploadError);
    } finally {
      setUploading(false);
    }
  };

  const shown = (items ?? []).filter((f) => f.name.toLowerCase().includes(filter.trim().toLowerCase()));
  const full = selected.length >= MAX_ATTACHMENTS;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-background/80" onClick={onClose}>
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="attach-picker-title"
        tabIndex={-1}
        onKeyDown={onKeyDown}
        onClick={(e) => e.stopPropagation()}
        className="w-[30rem] max-w-[calc(100vw-2rem)] rounded-xl border bg-card p-5 text-sm shadow-xl focus:outline-none"
      >
        <h2 id="attach-picker-title" className="text-sm font-semibold">{t.tutor.attPickerTitle}</h2>
        <p className="mt-1 truncate text-xs text-muted-foreground">{folder ? folder.relPath : t.tutor.attRoot}</p>
        <div className="mt-3 flex items-center gap-2">
          <button type="button" aria-label={t.tutor.attUp} disabled={!folder} onClick={() => void goUp()} className={BTN}>
            <ArrowUp className="size-3.5" aria-hidden="true" />
          </button>
          <input
            type="search"
            aria-label={t.tutor.attFilter}
            placeholder={t.tutor.attFilter}
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            className="w-full rounded-md border bg-background px-2 py-1.5 text-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          />
        </div>
        <div className="mt-3 max-h-64 overflow-y-auto">
          {error ? (
            <div role="alert" className="flex flex-col items-start gap-2 text-xs text-destructive">
              <p>{error}</p>
              <button type="button" onClick={() => setReload((n) => n + 1)} className={BTN}>{t.common.retry}</button>
            </div>
          ) : items === null ? (
            <p role="status" className="text-xs text-muted-foreground">{t.tutor.attLoading}</p>
          ) : shown.length === 0 ? (
            <p className="text-xs text-muted-foreground">{t.tutor.attEmptyFolder}</p>
          ) : (
            <ul className="flex flex-col gap-1">
              {shown.map((f) => {
                const checked = selected.some((a) => a.entryId === f.id);
                return (
                  <li key={f.id} className="flex items-center gap-2 rounded-md px-1 py-1 hover:bg-accent">
                    <input
                      type="checkbox"
                      aria-label={fill(t.tutor.attSelect, { name: f.name })}
                      checked={checked}
                      disabled={!checked && full}
                      onChange={() => setSelected((cur) => toggleSelection(cur, fromEntry(f)))}
                    />
                    {f.kind === 'folder' ? (
                      <button type="button" aria-label={fill(t.tutor.attOpenFolder, { name: f.name })} onClick={() => { setFilter(''); setFolder(f); }} className="flex min-w-0 items-center gap-1.5 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
                        <Folder className="size-4 shrink-0" aria-hidden="true" />
                        <span className="truncate">{f.name}</span>
                      </button>
                    ) : (
                      <span className="flex min-w-0 items-center gap-1.5">
                        <FileText className="size-4 shrink-0" aria-hidden="true" />
                        <span className="truncate">{f.name}</span>
                      </span>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </div>
        <p aria-live="polite" className="mt-2 text-xs text-muted-foreground">
          {fill(t.tutor.attSelected, { n: selected.length, max: MAX_ATTACHMENTS })}
          {full ? ` ${fill(t.tutor.attMax, { max: MAX_ATTACHMENTS })}` : ''}
        </p>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <input
            ref={fileInput}
            type="file"
            accept=".md,.pdf,application/pdf,text/markdown"
            className="sr-only"
            tabIndex={-1}
            aria-hidden="true"
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = '';
              if (file) void upload(file);
            }}
          />
          <button type="button" disabled={uploading || full} onClick={() => fileInput.current?.click()} className={`${BTN} flex items-center gap-1`}>
            <Upload className="size-3.5" aria-hidden="true" />
            {uploading ? t.tutor.attUploading : t.tutor.attUpload}
          </button>
          <span className="flex-1" />
          <button type="button" onClick={onClose} className={BTN}>{t.tutor.attCancel}</button>
          <button type="button" onClick={() => onConfirm(selected)} className={`${BTN} bg-primary text-primary-foreground hover:bg-primary/90`}>{t.tutor.attConfirm}</button>
        </div>
      </div>
    </div>
  );
}
