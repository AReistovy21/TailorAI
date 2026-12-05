import { AlertCircle, Database, RefreshCw, Upload } from 'lucide-react';
import { useRef, useState } from 'react';
import { GLASS_INSET_CLASS, GlassPanel } from '@/components/ui/GlassPanel';
import { cn } from '@/lib/utils';
import {
  formatArtifactDate,
  formatBytes,
  formatIntegerCount,
  shortenHashCompact,
} from '../format';
import type { ImportTrainingDatasetInput } from '../api';
import type { DatasetsLoadStatus } from '../hooks/useTrainingDatasets';
import type { TrainingErrorState } from '../hooks/useTrainingSetup';
import { useTrainingT } from '../i18n';
import { createDatasetImportFormSchema, type TrainingDataset } from '../schemas';

export interface DatasetsPanelProps {
  datasets: TrainingDataset[];
  total: number;
  offset: number;
  pageSize: number;
  status: DatasetsLoadStatus;
  isRefreshing: boolean;
  error: TrainingErrorState | null;
  isImporting: boolean;
  importError: TrainingErrorState | null;
  onClearImportError: () => void;
  onImportDataset: (input: ImportTrainingDatasetInput) => Promise<TrainingDataset | null>;
  onPageChange: (nextOffset: number) => void;
  onRetry: () => Promise<void>;
}

export function DatasetsPanel({
  datasets,
  total,
  offset,
  pageSize,
  status,
  isRefreshing,
  error,
  isImporting,
  importError,
  onClearImportError,
  onImportDataset,
  onPageChange,
  onRetry,
}: DatasetsPanelProps) {
  const { language, t, tt } = useTrainingT();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [datasetName, setDatasetName] = useState('');
  const [fileError, setFileError] = useState<string | null>(null);
  const [nameError, setNameError] = useState<string | null>(null);

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setFileError(null);
    setNameError(null);
    onClearImportError();

    const schema = createDatasetImportFormSchema(tt);
    const result = schema.safeParse({
      file: selectedFile,
      name: datasetName,
    });

    if (!result.success) {
      let nextFileError: string | null = null;
      let nextNameError: string | null = null;
      for (const issue of result.error.issues) {
        const key = issue.path[0];
        if (key === 'file' && !nextFileError) {
          nextFileError = issue.message;
        }
        if (key === 'name' && !nextNameError) {
          nextNameError = issue.message;
        }
      }
      setFileError(nextFileError);
      setNameError(nextNameError);
      return;
    }

    const created = await onImportDataset({
      file: result.data.file,
      name: result.data.name || undefined,
    });

    if (created) {
      setSelectedFile(null);
      setDatasetName('');
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  };

  const hasDatasets = status === 'ready' && datasets.length > 0;
  const rangeStart = offset + 1;
  const rangeEnd = Math.min(offset + datasets.length, total);

  return (
    <GlassPanel
      aria-labelledby="training-datasets-heading"
      aria-busy={status === 'loading' || isRefreshing}
      className="space-y-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-2.5">
          <Database className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
          <div>
            <h2
              id="training-datasets-heading"
              className="text-[17px] font-semibold tracking-tight text-ink"
            >
              {tt.datasets.heading}
            </h2>
            <p className="mt-0.5 text-xs text-muted">{tt.datasets.subtitle}</p>
          </div>
        </div>

        <button
          type="button"
          disabled={status === 'loading' || isRefreshing}
          onClick={() => void onRetry()}
          className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
        >
          <RefreshCw
            className={cn('h-3.5 w-3.5', isRefreshing && 'motion-safe:animate-spin')}
            aria-hidden="true"
          />
          <span>{t.common.refresh}</span>
        </button>
      </div>

      <form onSubmit={(event) => void handleSubmit(event)} noValidate className="space-y-3">
        <div className="grid gap-3 md:grid-cols-12 md:items-end">
          <div className="min-w-0 md:col-span-5">
            <div className="flex items-center justify-between gap-2">
              <label htmlFor="training-dataset-file" className="block text-xs font-medium text-muted">
                {tt.datasets.fileLabel}
              </label>
              <span className="text-[11px] text-faint">{tt.datasets.fileHint}</span>
            </div>
            <input
              ref={fileInputRef}
              id="training-dataset-file"
              name="file"
              type="file"
              accept=".jsonl,application/jsonl,text/plain"
              aria-invalid={fileError ? 'true' : undefined}
              onChange={(event) => {
                const file = event.target.files?.[0] ?? null;
                setSelectedFile(file);
                setFileError(null);
                onClearImportError();
              }}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 block w-full px-3 py-2 text-xs text-ink file:mr-3 file:rounded-full file:border file:border-white/15 file:bg-white/10 file:px-3 file:py-1 file:text-xs file:font-medium file:text-ink hover:file:bg-white/15 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
            />
          </div>

          <div className="min-w-0 md:col-span-4">
            <label htmlFor="training-dataset-name" className="block text-xs font-medium text-muted">
              {tt.datasets.nameLabel}
            </label>
            <input
              id="training-dataset-name"
              name="name"
              type="text"
              autoComplete="off"
              spellCheck={false}
              value={datasetName}
              placeholder={tt.datasets.namePlaceholder}
              aria-invalid={nameError ? 'true' : undefined}
              onChange={(event) => {
                setDatasetName(event.target.value);
                setNameError(null);
              }}
              className={cn(
                GLASS_INSET_CLASS,
                'mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
            />
          </div>

          <div className="md:col-span-3">
            <button
              type="submit"
              disabled={isImporting}
              className="inline-flex w-full items-center justify-center gap-2 rounded-[14px] bg-accent px-4 py-2.5 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Upload className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{isImporting ? tt.datasets.importingButton : tt.datasets.importButton}</span>
            </button>
          </div>
        </div>

        {fileError ? <p className="text-xs text-danger">{fileError}</p> : null}
        {nameError ? <p className="text-xs text-danger">{nameError}</p> : null}

        {importError ? (
          <div
            role="alert"
            aria-live="polite"
            className="flex items-start gap-2 rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg p-3.5 text-xs text-bannerErrorTitle"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <div className="min-w-0 space-y-1">
              <p className="font-medium text-ink">{importError.message}</p>
              {importError.code ? (
                <p className="font-mono text-[11px] text-bannerErrorTitle">
                  <code translate="no">{importError.code}</code>
                </p>
              ) : null}
              {importError.serverMessage && importError.serverMessage !== importError.message ? (
                <p className="break-words text-bannerErrorTitle">{importError.serverMessage}</p>
              ) : null}
            </div>
          </div>
        ) : null}
      </form>

      {status === 'loading' ? (
        <div className={cn(GLASS_INSET_CLASS, 'p-4 text-xs text-muted')}>
          {tt.datasets.loading}
        </div>
      ) : null}

      {status === 'error' && error ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg p-4 text-xs text-bannerErrorTitle"
        >
          <div className="flex items-start gap-2">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <div className="space-y-0.5">
              <p className="font-medium text-ink">{error.message}</p>
              {error.code ? (
                <code translate="no" className="font-mono text-[11px] text-bannerErrorTitle">
                  {error.code}
                </code>
              ) : null}
            </div>
          </div>
          <button
            type="button"
            onClick={() => void onRetry()}
            className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.common.retry}</span>
          </button>
        </div>
      ) : null}

      {status === 'ready' && datasets.length === 0 ? (
        <div className="space-y-1 py-2">
          <p className="text-sm font-semibold text-ink">{tt.datasets.emptyTitle}</p>
          <p className="text-xs text-muted">{tt.datasets.emptyDescription}</p>
        </div>
      ) : null}

      {hasDatasets ? (
        <>
          <div className="hidden grid-cols-12 px-4 text-[11px] font-medium text-faint xl:grid">
            <span className="col-span-4">{tt.datasets.colName}</span>
            <span className="col-span-2">{tt.datasets.colFormat}</span>
            <span className="col-span-1">{tt.datasets.colRows}</span>
            <span className="col-span-2">{tt.datasets.colSize}</span>
            <span className="col-span-1">{tt.datasets.colHash}</span>
            <span className="col-span-2 text-right">{tt.datasets.colCreated}</span>
          </div>

          <ul className="space-y-2">
            {datasets.map((dataset) => (
              <li
                key={dataset.id}
                className={cn(
                  GLASS_INSET_CLASS,
                  'grid grid-cols-1 gap-2 px-4 py-3 xl:grid-cols-12 xl:items-center',
                )}
              >
                <div className="min-w-0 xl:col-span-4">
                  <p translate="no" className="truncate text-xs font-semibold text-ink">
                    {dataset.name}
                  </p>
                </div>

                <div className="xl:col-span-2">
                  <span
                    translate="no"
                    className="inline-flex rounded-full border border-white/15 bg-white/5 px-2.5 py-0.5 font-mono text-[11px] text-accent"
                  >
                    {dataset.format === 'instruction'
                      ? tt.datasets.formatInstruction
                      : tt.datasets.formatChat}
                  </span>
                </div>

                <div className="font-mono text-xs tabular-nums text-ink xl:col-span-1">
                  {formatIntegerCount(dataset.rows, language)}
                </div>

                <div className="font-mono text-xs tabular-nums text-muted xl:col-span-2">
                  {formatBytes(dataset.sizeBytes, language, t)}
                </div>

                <div className="xl:col-span-1">
                  <code translate="no" title={dataset.sha256} className="font-mono text-[11px] text-ink/80">
                    {shortenHashCompact(dataset.sha256, t)}
                  </code>
                </div>

                <div className="text-xs tabular-nums text-muted xl:col-span-2 xl:text-right">
                  {formatArtifactDate(dataset.createdAt, language, t)}
                </div>
              </li>
            ))}
          </ul>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1 text-xs text-muted">
            <span className="font-mono tabular-nums">
              {rangeStart}-{rangeEnd} {tt.datasets.rangeOf} {total}
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={offset === 0}
                onClick={() => onPageChange(Math.max(0, offset - pageSize))}
                className="rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-45"
              >
                {t.common.previous}
              </button>
              <button
                type="button"
                disabled={offset + datasets.length >= total}
                onClick={() => onPageChange(offset + pageSize)}
                className="rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-45"
              >
                {t.common.next}
              </button>
            </div>
          </div>
        </>
      ) : null}
    </GlassPanel>
  );
}
