// Drop zone, row list and queue modelled on LearnHarness components/notes-import.tsx and notes-import-queue.ts (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import { useRef, useState, type ChangeEvent, type DragEvent, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { EYEBROW, Notice, PageHeader } from '@/components/ui/page-kit';
import { SettingsSegmentedControl } from '@/components/ui/settings-controls';
import { StatusBadge } from '@/components/ui/status-badge';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, mapErrorCodeMessage, useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { importNotes, type ImportSourceKind } from '../api';
import { IMPORT_CONCURRENCY, runPool, settleRow, type ImportRow } from '../notes-import-queue';

const MAX_FILES = 20;
const ACCEPTED_EXTENSIONS = '.txt,.md,.pdf,.png,.jpg,.jpeg';

export function NoteImportPage() {
  const t = useT();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const nextId = useRef(0);

  const [rows, setRows] = useState<ImportRow[]>([]);
  const [sourceKind, setSourceKind] = useState<ImportSourceKind>('upload');
  const [isDragging, setIsDragging] = useState(false);
  const [isRunning, setIsRunning] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const patchRow = (id: number, patch: Partial<ImportRow>) =>
    setRows((prev) => prev.map((row) => (row.id === id ? { ...row, ...patch } : row)));

  const addFiles = (incoming: FileList | File[]) => {
    const incomingList = Array.from(incoming);
    setErrorMessage(null);
    if (rows.length + incomingList.length > MAX_FILES) {
      setErrorMessage(t.noteImport.tooManyFilesError);
      return;
    }
    setRows((prev) => [
      ...prev,
      ...incomingList.map((file): ImportRow => ({ id: nextId.current++, file, status: 'queued' })),
    ]);
  };

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    if (event.target.files && event.target.files.length > 0) {
      addFiles(event.target.files);
      event.target.value = '';
    }
  };

  const handleDragOver = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
    if (event.dataTransfer.files && event.dataTransfer.files.length > 0) {
      addFiles(event.dataTransfer.files);
    }
  };

  const removeRow = (id: number) => {
    setRows((prev) => prev.filter((row) => row.id !== id));
    setErrorMessage(null);
  };

  const importOne = async (row: ImportRow) => {
    patchRow(row.id, { status: 'importing' });
    try {
      patchRow(row.id, settleRow(await importNotes([row.file], sourceKind)));
    } catch (error) {
      patchRow(row.id, {
        status: 'failed',
        failure: {
          code: error instanceof ApiError ? (error.code) : 'error',
          message: mapDomainErrorMessage(error, t, t.noteImport.submitError),
        },
      });
    }
  };

  const handleStart = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setErrorMessage(null);
    const pending = rows.filter((row) => row.status === 'queued');
    if (pending.length === 0) {
      setErrorMessage(t.errors.codes.no_files);
      return;
    }
    setIsRunning(true);
    try {
      await runPool(pending, IMPORT_CONCURRENCY, importOne);
    } finally {
      setIsRunning(false);
    }
  };

  const formatFailedReason = (failure: { code: string; message: string }) =>
    failure.code === 'ocr_unavailable' ? t.noteImport.ocrHint : mapErrorCodeMessage(failure.code, t, failure.message);

  const statusText: Record<ImportRow['status'], string> = {
    queued: t.noteImport.statusQueued,
    importing: t.noteImport.statusImporting,
    created: t.noteImport.statusCreated,
    updated: t.noteImport.statusUpdated,
    failed: t.noteImport.statusFailed,
  };
  const statusColor: Partial<Record<ImportRow['status'], string>> = {
    created: 'var(--lh-success)',
    failed: 'var(--lh-error)',
  };
  const queuedCount = rows.filter((row) => row.status === 'queued').length;

  return (
    <section aria-labelledby="note-import-heading" className="mx-auto max-w-3xl space-y-6">
      <div className="space-y-3">
        <Button asChild variant="ghost" size="sm">
          <Link to="/notes">← {t.noteImport.backToNotes}</Link>
        </Button>
        <PageHeader id="note-import-heading" title={t.noteImport.heading} subtitle={t.noteImport.subtitle} />
      </div>

      <form onSubmit={(e) => void handleStart(e)} className="space-y-5" noValidate>
        <div
          data-testid="import-dropzone"
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          className={cn(
            'rounded-xl border border-dashed p-8 text-center transition-colors',
            isDragging ? 'border-primary bg-accent' : 'bg-card hover:bg-accent/40',
          )}
        >
          <p className="text-sm">{t.noteImport.dropzoneTitle}</p>
          <p className="mt-1 text-xs text-muted-foreground">{t.noteImport.dropzoneSubtitle}</p>
          <div className="mt-4">
            <label
              htmlFor="note-import-files"
              className="inline-flex h-8 cursor-pointer items-center rounded-md border bg-background px-3 text-sm font-medium transition-colors hover:bg-accent"
            >
              <span>{t.noteImport.browseButton}</span>
              <input
                ref={fileInputRef}
                id="note-import-files"
                name="files"
                type="file"
                multiple
                accept={ACCEPTED_EXTENSIONS}
                onChange={handleFileChange}
                className="sr-only"
              />
            </label>
          </div>
        </div>

        <fieldset className="space-y-2">
          <legend className={EYEBROW}>{t.noteImport.sourceKindLabel}</legend>
          <SettingsSegmentedControl<ImportSourceKind>
            label={t.noteImport.sourceKindLabel}
            value={sourceKind}
            onChange={setSourceKind}
            options={[
              { value: 'upload', label: t.noteImport.sourceUpload },
              { value: 'samsung', label: t.noteImport.sourceSamsung },
            ]}
          />
        </fieldset>

        {rows.length > 0 ? (
          <div className="space-y-2" aria-live="polite">
            <div className="flex items-center justify-between gap-2">
              <h2 className={`tabular-nums ${EYEBROW}`}>
                {t.noteImport.selectedFilesHeading} ({rows.length}/{MAX_FILES})
              </h2>
              <button
                type="button"
                disabled={isRunning}
                onClick={() => setRows([])}
                className="text-xs text-muted-foreground transition-colors hover:text-foreground disabled:opacity-40"
              >
                {t.noteImport.clearFiles}
              </button>
            </div>
            <ul className="flex flex-col gap-1">
              {rows.map((row) => (
                <li key={row.id} data-testid="import-row" data-status={row.status} className="rounded-lg px-3 py-2">
                  <div className="flex items-center justify-between gap-3">
                    <span className="truncate font-mono text-xs">{row.file.name}</span>
                    <span className="flex shrink-0 items-center gap-3">
                      <StatusBadge text={statusText[row.status]} color={statusColor[row.status]} />
                      {row.noteId ? (
                        <Link
                          to={`/notes/${row.noteId}`}
                          className="text-xs text-foreground underline-offset-2 hover:underline"
                        >
                          {t.noteImport.openNote}
                        </Link>
                      ) : null}
                      {row.status === 'queued' ? (
                        <button
                          type="button"
                          aria-label={`${t.noteImport.removeFile} ${row.file.name}`}
                          onClick={() => removeRow(row.id)}
                          className="text-xs text-muted-foreground/70 hover:text-error"
                        >
                          ×
                        </button>
                      ) : null}
                    </span>
                  </div>
                  {row.failure ? (
                    <p role="alert" className="mt-1 whitespace-pre-wrap break-words text-xs text-error">
                      {formatFailedReason(row.failure)}
                    </p>
                  ) : null}
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        {errorMessage ? <Notice>{errorMessage}</Notice> : null}

        <div>
          <Button type="submit" size="sm" disabled={isRunning || queuedCount === 0}>
            {isRunning ? t.noteImport.submittingButton : t.noteImport.submitButton}
          </Button>
        </div>
      </form>
    </section>
  );
}
