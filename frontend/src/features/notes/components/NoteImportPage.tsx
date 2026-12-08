import { useRef, useState, type ChangeEvent, type DragEvent, type FormEvent } from 'react';
import { ArrowLeft, FileUp, Trash2, Upload } from 'lucide-react';
import { Link } from 'react-router-dom';
import { mapDomainErrorMessage, mapErrorCodeMessage, useT } from '@/lib/i18n';
import { importNotes, type ImportResult, type ImportSourceKind } from '../api';

const MAX_FILES = 20;
const ACCEPTED_EXTENSIONS = '.txt,.md,.pdf,.png,.jpg,.jpeg';

export function NoteImportPage() {
  const t = useT();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [files, setFiles] = useState<File[]>([]);
  const [sourceKind, setSourceKind] = useState<ImportSourceKind>('upload');
  const [isDragging, setIsDragging] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [result, setResult] = useState<ImportResult | null>(null);

  const addFiles = (incoming: FileList | File[]) => {
    const incomingList = Array.from(incoming);
    setErrorMessage(null);
    setResult(null);

    setFiles((prev) => {
      const next = [...prev, ...incomingList];
      if (next.length > MAX_FILES) {
        setErrorMessage(t.noteImport.tooManyFilesError);
        return prev;
      }
      return next;
    });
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

  const removeFileAt = (index: number) => {
    setFiles((prev) => prev.filter((_, idx) => idx !== index));
    setErrorMessage(null);
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setErrorMessage(null);

    if (files.length === 0) {
      setErrorMessage(t.errors.codes.no_files);
      return;
    }
    if (files.length > MAX_FILES) {
      setErrorMessage(t.noteImport.tooManyFilesError);
      return;
    }

    setIsSubmitting(true);
    try {
      const importResult = await importNotes(files, sourceKind);
      setResult(importResult);
      setFiles([]);
    } catch (error) {
      setErrorMessage(mapDomainErrorMessage(error, t, t.noteImport.submitError));
    } finally {
      setIsSubmitting(false);
    }
  };

  const formatFailedReason = (code: string, message: string) => {
    if (code === 'ocr_unavailable') {
      return t.noteImport.ocrHint;
    }
    return mapErrorCodeMessage(code, t, message);
  };

  return (
    <section aria-labelledby="note-import-heading" className="mx-auto max-w-4xl space-y-6">
      <header className="space-y-2">
        <Link
          to="/notes"
          className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-2.5 py-1.5 text-[12.5px] font-medium text-ink transition-colors hover:border-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{t.noteImport.backToNotes}</span>
        </Link>
        <h1 id="note-import-heading" className="text-xl font-semibold text-ink">
          {t.noteImport.heading}
        </h1>
        <p className="text-[13px] text-muted-foreground">{t.noteImport.subtitle}</p>
      </header>

      <form
        onSubmit={(e) => void handleSubmit(e)}
        className="rounded-panel border border-border bg-surface p-6 space-y-5"
        noValidate
      >
        <div
          data-testid="import-dropzone"
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          className={`rounded-field border-2 border-dashed p-8 text-center transition-colors ${
            isDragging
              ? 'border-ring bg-accent'
              : 'border-borderRaised bg-elevated hover:border-muted-foreground'
          }`}
        >
          <FileUp className="mx-auto mb-3 h-8 w-8 text-foreground" aria-hidden="true" />
          <p className="text-sm font-medium text-ink">{t.noteImport.dropzoneTitle}</p>
          <p className="mt-1 text-[12.5px] text-muted-foreground">{t.noteImport.dropzoneSubtitle}</p>

          <div className="mt-4">
            <label
              htmlFor="note-import-files"
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-control border border-borderRaised bg-surface px-3.5 py-2 text-[13px] font-medium text-ink transition-colors hover:border-ring focus-within:ring-2 focus-within:ring-ring"
            >
              <Upload className="h-4 w-4 text-foreground" aria-hidden="true" />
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
          <legend className="text-xs font-medium text-muted-foreground">{t.noteImport.sourceKindLabel}</legend>
          <div className="flex flex-wrap gap-3">
            <label className="inline-flex cursor-pointer items-center gap-2 rounded-control border border-borderRaised bg-elevated px-3.5 py-2 text-[13px] text-ink has-[:checked]:border-ring has-[:checked]:bg-accent">
              <input
                type="radio"
                name="sourceKind"
                value="upload"
                checked={sourceKind === 'upload'}
                onChange={() => setSourceKind('upload')}
                className="text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              />
              <span>{t.noteImport.sourceUpload}</span>
            </label>

            <label className="inline-flex cursor-pointer items-center gap-2 rounded-control border border-borderRaised bg-elevated px-3.5 py-2 text-[13px] text-ink has-[:checked]:border-ring has-[:checked]:bg-accent">
              <input
                type="radio"
                name="sourceKind"
                value="samsung"
                checked={sourceKind === 'samsung'}
                onChange={() => setSourceKind('samsung')}
                className="text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              />
              <span>{t.noteImport.sourceSamsung}</span>
            </label>
          </div>
        </fieldset>

        {files.length > 0 ? (
          <div className="space-y-2">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-xs font-medium text-muted-foreground tabular-nums">
                {t.noteImport.selectedFilesHeading} ({files.length}/{MAX_FILES})
              </h2>
              <button
                type="button"
                onClick={() => setFiles([])}
                className="text-xs text-muted-foreground hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                {t.noteImport.clearFiles}
              </button>
            </div>
            <ul className="divide-y divide-border rounded-field border border-border bg-elevated">
              {files.map((file, idx) => (
                <li
                  key={`${file.name}-${idx}`}
                  className="flex items-center justify-between gap-3 px-3.5 py-2"
                >
                  <span className="truncate font-mono text-[12.5px] text-ink">{file.name}</span>
                  <button
                    type="button"
                    aria-label={`${t.noteImport.removeFile} ${file.name}`}
                    onClick={() => removeFileAt(idx)}
                    className="rounded p-1 text-muted-foreground hover:text-danger focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        {errorMessage ? (
          <p role="alert" className="text-[13px] text-danger">
            {errorMessage}
          </p>
        ) : null}

        <div>
          <button
            type="submit"
            disabled={isSubmitting || files.length === 0}
            className="inline-flex items-center gap-1.5 rounded-control bg-primary px-4 py-2 text-[13px] font-semibold text-primary-foreground transition-colors hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
          >
            <Upload className="h-4 w-4" aria-hidden="true" />
            <span>
              {isSubmitting ? t.noteImport.submittingButton : t.noteImport.submitButton}
            </span>
          </button>
        </div>
      </form>

      {result ? (
        <div
          aria-live="polite"
          className="rounded-panel border border-border bg-surface p-6 space-y-5"
        >
          <h2 className="text-base font-semibold text-ink">{t.noteImport.resultsHeading}</h2>

          {result.items.length > 0 ? (
            <div className="space-y-2">
              <h3 className="text-xs font-medium text-muted-foreground">{t.noteImport.importedHeading}</h3>
              <div className="overflow-x-auto rounded-field border border-border">
                <table className="w-full text-left text-[13px]">
                  <thead className="border-b border-border bg-elevated text-xs text-muted-foreground">
                    <tr>
                      <th className="px-4 py-2.5 font-medium">{t.noteImport.fileCol}</th>
                      <th className="px-4 py-2.5 font-medium">{t.noteImport.statusCol}</th>
                      <th className="px-4 py-2.5 font-medium">{t.noteImport.actionCol}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {result.items.map((item) => (
                      <tr key={item.noteId} className="bg-surface">
                        <td className="px-4 py-2.5 font-mono text-[12.5px] text-ink">
                          {item.fileName}
                        </td>
                        <td className="px-4 py-2.5">
                          <span
                            className={`inline-flex rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
                              item.status === 'created'
                                ? 'border-ok/40 bg-ok/10 text-ok'
                                : 'border-ring/40 bg-accent text-foreground'
                            }`}
                          >
                            {item.status === 'created'
                              ? t.noteImport.statusCreated
                              : t.noteImport.statusUpdated}
                          </span>
                        </td>
                        <td className="px-4 py-2.5">
                          <Link
                            to={`/notes/${item.noteId}`}
                            className="text-[12.5px] font-medium text-foreground hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                          >
                            {t.noteImport.openNote}
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : null}

          {result.failed.length > 0 ? (
            <div className="space-y-2">
              <h3 className="text-xs font-medium text-danger">{t.noteImport.failedHeading}</h3>
              <div className="overflow-x-auto rounded-field border border-danger/40">
                <table className="w-full text-left text-[13px]">
                  <thead className="border-b border-border bg-elevated text-xs text-muted-foreground">
                    <tr>
                      <th className="px-4 py-2.5 font-medium">{t.noteImport.fileCol}</th>
                      <th className="px-4 py-2.5 font-medium">{t.noteImport.reasonCol}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {result.failed.map((fail, idx) => (
                      <tr key={`${fail.fileName}-${idx}`} className="bg-surface">
                        <td className="px-4 py-2.5 font-mono text-[12.5px] text-ink">
                          {fail.fileName}
                        </td>
                        <td className="px-4 py-2.5 text-[13px] text-danger">
                          {formatFailedReason(fail.code, fail.message)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
