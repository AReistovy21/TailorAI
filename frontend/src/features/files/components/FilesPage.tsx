// Layout in the look of LearnHarness lists and empty states (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import { File, FileText, Folder, FileType, Image as ImageIcon } from 'lucide-react';
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { ConfirmDeleteDialog, EmptyState, ErrorLine, EYEBROW, Notice, PageHeader } from '@/components/ui/page-kit';
import { getLocale, useLanguage, useT } from '@/lib/i18n';
import { setShellTitle } from '@/lib/shellTitle';
import { useLabQuery } from '@/lib/useLabQuery';
import {
  createDocument,
  createFolder,
  deleteFile,
  downloadFile,
  getFile,
  listFiles,
  renameFile,
  uploadPdf,
  importVault,
  type VaultResult,
  type FileKind,
  type FileRead,
} from '../api';
import { fileErrorMessage, formatSize } from '../errors';
import { pdfUploadProblem } from '../pdf';
import { FileViewer } from './FileViewer';
import { MoveDialog } from './MoveDialog';
import { VaultResultPanel } from './VaultResultPanel';
import { prepareVault } from '../vaultFiles';

const PAGE_SIZE = 50;

type Form = { mode: 'folder' | 'doc' } | { mode: 'rename'; entry: FileRead };

const KIND_ICON: Record<FileKind, typeof File> = { folder: Folder, md: FileText, pdf: FileType, image: ImageIcon };

/** Page title: the folders from the root down; when a file is open its name is last. Folders link back. */
function PathTitle({ targetId }: { targetId: string | null }) {
  const t = useT();
  const [chain, setChain] = useState<FileRead[]>([]);
  useEffect(() => {
    let live = true;
    (async () => {
      const acc: FileRead[] = [];
      let id: string | null = targetId;
      for (let i = 0; id && i < 32; i += 1) {
        const f: FileRead = await getFile(id);
        acc.unshift(f);
        id = f.parentId;
      }
      if (live) setChain(acc);
    })().catch(() => live && setChain([]));
    return () => {
      live = false;
    };
  }, [targetId]);
  const nav = (
    <nav aria-label={t.files.breadcrumbLabel} className="flex items-center gap-x-2 truncate">
      {chain.length === 0 ? (
        <span aria-current="page">{t.files.heading}</span>
      ) : (
        chain.map((f, i) => (
          <span key={f.id} className="flex items-center gap-2">
            {i > 0 && <span aria-hidden className="text-muted-foreground">/</span>}
            {i === chain.length - 1 ? (
              <span aria-current="page">{f.name}</span>
            ) : (
              <Link to={`/files?folder=${f.id}`} className="text-muted-foreground hover:text-foreground">{f.name}</Link>
            )}
          </span>
        ))
      )}
    </nav>
  );
  // The title lives in the shell's top bar; the page keeps an invisible heading for screen readers.
  useEffect(() => {
    setShellTitle(nav);
    return () => setShellTitle(null);
  }, [nav]);
  return <span className="sr-only">{t.files.heading}</span>;
}

export function FilesPage() {
  const t = useT();
  const { language } = useLanguage();
  const [params, setParams] = useSearchParams();
  const folderId = params.get('folder');
  const openId = params.get('open');

  const [offset, setOffset] = useState(0);
  const [form, setForm] = useState<Form | null>(null);
  const [name, setName] = useState('');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [toDelete, setToDelete] = useState<FileRead | null>(null);
  const [deleteFailure, setDeleteFailure] = useState<string | null>(null);
  const [toMove, setToMove] = useState<FileRead | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const vaultInput = useRef<HTMLInputElement>(null);
  const vaultButton = useRef<HTMLButtonElement>(null);
  const [vaultResult, setVaultResult] = useState<VaultResult | null>(null);

  useEffect(() => setOffset(0), [folderId]);

  const fetcher = useCallback(() => listFiles(folderId, PAGE_SIZE, offset), [folderId, offset]);
  const { data, status, errorMessage, refresh } = useLabQuery(fetcher, t.errors.forbidden, t.files.loadError);

  if (openId) return (
    <section aria-labelledby="files-heading" className="space-y-4">
      <PageHeader id="files-heading" title={<PathTitle targetId={openId} />} />
      <FileViewer entryId={openId} />
    </section>
  );

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const dateFormatter = new Intl.DateTimeFormat(getLocale(language), { dateStyle: 'medium', timeStyle: 'short' });
  const kindLabel: Record<FileKind, string> = { folder: t.files.kindFolder, md: t.files.kindMd, pdf: t.files.kindPdf, image: t.files.kindImage };

  const openForm = (next: Form) => {
    setForm(next);
    setName(next.mode === 'rename' ? next.entry.name : '');
    setNotice(null);
  };

  const run = async (action: () => Promise<unknown>, fallback: string): Promise<boolean> => {
    setBusy(true);
    setNotice(null);
    try {
      await action();
      await refresh();
      return true;
    } catch (e) {
      setNotice(fileErrorMessage(e, t, fallback));
      return false;
    } finally {
      setBusy(false);
    }
  };

  const submitForm = async (event: FormEvent) => {
    event.preventDefault();
    if (!form || name.trim() === '') return;
    const clean = name.trim();
    const current = form;
    const action = () => {
      if (current.mode === 'rename') return renameFile(current.entry.id, clean);
      if (current.mode === 'folder') return createFolder(folderId, clean);
      return createDocument(folderId, clean.toLowerCase().endsWith('.md') ? clean : `${clean}.md`);
    };
    const ok = await run(action, t.files.actionError);
    if (ok) setForm(null);
  };

  const onPick = async (file: File | undefined) => {
    if (fileInput.current) fileInput.current.value = '';
    if (!file) return;
    const problem = pdfUploadProblem(file);
    if (problem) return setNotice(problem === 'type' ? t.files.uploadWrongType : t.files.uploadTooLarge);
    await run(() => uploadPdf(folderId, file), t.files.actionError);
  };

  const onPickVault = async (list: FileList | null) => {
    const all = list ? Array.from(list) : [];
    if (vaultInput.current) vaultInput.current.value = '';
    if (all.length === 0) return;
    const { files, paths, problem } = prepareVault(all);
    setVaultResult(null);
    if (problem) return setNotice(t.files.vault[problem]);
    const ok = await run(async () => setVaultResult(await importVault(folderId, files, paths)), t.files.actionError);
    if (!ok) vaultButton.current?.focus();
  };

  const confirmDelete = async () => {
    if (!toDelete) return;
    setBusy(true);
    try {
      await deleteFile(toDelete.id);
      setToDelete(null);
      setDeleteFailure(null);
      await refresh();
    } catch (e) {
      setDeleteFailure(fileErrorMessage(e, t, t.files.actionError));
    } finally {
      setBusy(false);
    }
  };

  const openEntry = (e: FileRead) => setParams(e.kind === 'folder' ? { folder: e.id } : { open: e.id });
  const formLabel = form?.mode === 'rename' ? t.files.rename : t.files.create;

  return (
    <section aria-labelledby="files-heading" className="mx-auto max-w-3xl space-y-6">
      <PageHeader
        id="files-heading"
        title={<PathTitle targetId={folderId} />}
        subtitle={t.files.subtitle}
        actions={
          <>
            <Button variant="outline" size="sm" onClick={() => openForm({ mode: 'folder' })}>{t.files.newFolder}</Button>
            <Button variant="outline" size="sm" onClick={() => openForm({ mode: 'doc' })}>{t.files.newDocument}</Button>
            <Button size="sm" disabled={busy} onClick={() => fileInput.current?.click()}>
              {busy ? t.files.uploading : t.files.uploadPdf}
            </Button>
            <Button ref={vaultButton} variant="outline" size="sm" disabled={busy} onClick={() => vaultInput.current?.click()}>
              {t.files.vault.button}
            </Button>
            <input
              ref={vaultInput}
              type="file"
              multiple
              {...{ webkitdirectory: '' }}
              aria-label={t.files.vault.button}
              tabIndex={-1}
              className="sr-only"
              onChange={(e) => void onPickVault(e.target.files)}
            />
            <input
              ref={fileInput}
              type="file"
              accept=".pdf"
              aria-label={t.files.uploadInputLabel}
              tabIndex={-1}
              className="sr-only"
              onChange={(e) => void onPick(e.target.files?.[0])}
            />
          </>
        }
      />

      {form ? (
        <form onSubmit={(e) => void submitForm(e)} className="flex flex-wrap items-end gap-2">
          <label className="flex flex-1 flex-col gap-1 text-xs text-muted-foreground">
            {t.files.nameLabel}
            <Input autoFocus value={name} maxLength={100} onChange={(e) => setName(e.target.value)} />
          </label>
          <Button type="submit" size="sm" disabled={busy || name.trim() === ''}>
            {busy ? t.files.creating : formLabel}
          </Button>
          <Button type="button" variant="ghost" size="sm" onClick={() => setForm(null)}>{t.common.cancel}</Button>
        </form>
      ) : null}

      {notice ? <Notice>{notice}</Notice> : null}
      {busy && !vaultResult ? <p role="status" className="text-xs text-muted-foreground">{t.files.vault.busy}</p> : null}
      {vaultResult ? <VaultResultPanel result={vaultResult} /> : null}

      {status === 'error' ? (
        <ErrorLine message={errorMessage ?? ''} retryLabel={t.common.retry} onRetry={() => void refresh()} />
      ) : status === 'loading' && data === null ? (
        <p role="status" className="text-xs text-muted-foreground/70">{t.files.loading}</p>
      ) : items.length === 0 ? (
        <EmptyState title={t.files.emptyTitle} description={t.files.emptyDescription} />
      ) : (
        <div className="space-y-3">
          <div className={`flex items-center justify-between px-3 ${EYEBROW}`}>
            <span>{t.files.nameLabel}</span>
            <span>{t.files.updatedLabel}</span>
          </div>
          <ul aria-label={t.files.listLabel} className="flex flex-col gap-1">
            {items.map((entry) => {
              const Icon = KIND_ICON[entry.kind];
              return (
                <li key={entry.id} className="flex items-center justify-between gap-2 rounded-lg px-3 py-1 hover:bg-accent/50">
                  <button
                    type="button"
                    onClick={() => openEntry(entry)}
                    className="flex min-w-0 flex-1 items-center gap-2 rounded-sm py-1 text-left text-sm outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
                  >
                    <Icon className="size-4 shrink-0 text-muted-foreground" aria-hidden />
                    <span className="truncate">{entry.name}</span>
                    <span className="shrink-0 text-xs text-muted-foreground">
                      {kindLabel[entry.kind]}
                      {entry.size !== null ? ` · ${formatSize(entry.size)}` : ''}
                    </span>
                  </button>
                  <span className="hidden shrink-0 text-xs tabular-nums text-muted-foreground sm:inline">
                    {dateFormatter.format(new Date(entry.updatedAt))}
                  </span>
                  <span className="flex shrink-0 gap-1">
                    <Button variant="ghost" size="xs" aria-label={`${t.files.rename} ${entry.name}`} onClick={() => openForm({ mode: 'rename', entry })}>
                      {t.files.rename}
                    </Button>
                    <Button variant="ghost" size="xs" aria-label={`${t.files.move} ${entry.name}`} onClick={() => setToMove(entry)}>
                      {t.files.move}
                    </Button>
                    {entry.kind !== 'folder' ? (
                      <Button
                        variant="ghost"
                        size="xs"
                        aria-label={`${t.files.download} ${entry.name}`}
                        onClick={() => void downloadFile(entry).catch((e: unknown) => setNotice(fileErrorMessage(e, t, t.files.actionError)))}
                      >
                        {t.files.download}
                      </Button>
                    ) : null}
                    <Button variant="ghost" size="xs" aria-label={`${t.files.delete} ${entry.name}`} onClick={() => { setDeleteFailure(null); setToDelete(entry); }}>
                      {t.files.delete}
                    </Button>
                  </span>
                </li>
              );
            })}
          </ul>

          {total > PAGE_SIZE || offset > 0 ? (
            <div className="flex items-center justify-between gap-4 px-3">
              <span className="text-xs tabular-nums text-muted-foreground">{t.files.totalLabel}: {total}</span>
              <div className="flex items-center gap-2">
                <Button variant="ghost" size="xs" disabled={offset === 0} onClick={() => setOffset((o) => Math.max(0, o - PAGE_SIZE))}>
                  {t.common.previous}
                </Button>
                <Button variant="ghost" size="xs" disabled={offset + PAGE_SIZE >= total} onClick={() => setOffset((o) => o + PAGE_SIZE)}>
                  {t.common.next}
                </Button>
              </div>
            </div>
          ) : null}
        </div>
      )}

      {toDelete ? (
        <ConfirmDeleteDialog
          title={`${t.files.deleteTitle} ${toDelete.name}`}
          body={t.files.deleteBody}
          confirmLabel={t.files.delete}
          cancelLabel={t.common.cancel}
          busy={busy}
          failure={deleteFailure}
          onConfirm={() => void confirmDelete()}
          onClose={() => setToDelete(null)}
        />
      ) : null}
      {toMove ? (
        <MoveDialog
          entry={toMove}
          onClose={() => setToMove(null)}
          onMoved={() => {
            setToMove(null);
            void refresh();
          }}
        />
      ) : null}
    </section>
  );
}
