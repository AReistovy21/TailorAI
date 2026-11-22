import { AlertCircle, CheckCircle2, HardDriveDownload, MessageSquare, RefreshCw } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Badge } from '@/components/ui/badge';
import type { ModelDownloadRead } from '@/features/downloads/schemas';
import { formatBytes, shortenSha256 } from '../format';
import type { DownloadedModelsStatus } from '../hooks/useDownloadedModels';

export interface DownloadedModelsSectionProps {
  downloads: ModelDownloadRead[];
  total: number;
  offset: number;
  pageSize: number;
  onPageChange: (nextOffset: number) => void;
  status: DownloadedModelsStatus;
  errorMessage: string | null;
  onRetry: () => Promise<void>;
}

function DownloadedModelCard({ download }: { download: ModelDownloadRead }) {
  const isFolder = download.kind === 'folder';
  return (
    <li className="rounded-2xl border border-borderSubtle bg-surface p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <HardDriveDownload
              className="h-4 w-4 shrink-0 text-primaryBright"
              aria-hidden="true"
            />
            <h3 translate="no" className="truncate text-sm font-semibold text-[#F8FAFC]">
              {download.modelId}
            </h3>
            <Badge variant="neutral">{isFolder ? 'Cartella' : 'File'}</Badge>
          </div>
          {isFolder ? (
            <p className="mt-1 truncate text-xs text-[#94A3B8]">
              Cartella completa del modello (config, tokenizer, pesi safetensors)
            </p>
          ) : (
            <p
              translate="no"
              className="mt-1 truncate font-mono text-xs text-[#94A3B8]"
              title={download.fileName}
            >
              {download.fileName}
            </p>
          )}
        </div>

        <Badge variant={download.sha256 ? 'success' : 'neutral'}>
          {download.sha256 ? (
            <>
              <CheckCircle2 className="h-3 w-3 shrink-0" aria-hidden="true" />
              <span>SHA-256 verificato</span>
            </>
          ) : (
            <span>Verifica non disponibile</span>
          )}
        </Badge>
      </div>

      <dl className="mt-4 grid grid-cols-2 gap-3 rounded-xl border border-borderSubtle bg-elevated p-3 text-xs">
        <div className="min-w-0">
          <dt className="text-[#94A3B8]">Dimensione</dt>
          <dd className="mt-1 font-mono font-medium tabular-nums text-[#F8FAFC]">
            {formatBytes(download.sizeBytes)}
          </dd>
        </div>
        <div className="min-w-0">
          <dt className="text-[#94A3B8]">{isFolder ? 'SHA-256 del manifest' : 'SHA-256'}</dt>
          <dd className="mt-1 truncate">
            {download.sha256 ? (
              <code
                translate="no"
                title={download.sha256}
                className="font-mono font-medium tabular-nums text-[#F8FAFC]"
              >
                {shortenSha256(download.sha256)}
              </code>
            ) : (
              <span className="text-[#64748B]">Non disponibile</span>
            )}
          </dd>
        </div>
      </dl>
    </li>
  );
}

export function DownloadedModelsSection({
  downloads,
  total,
  offset,
  pageSize,
  onPageChange,
  status,
  errorMessage,
  onRetry,
}: DownloadedModelsSectionProps) {
  const hasDownloads = status === 'ready' && downloads.length > 0;
  const hasPagination = total > pageSize;
  const rangeStart = offset + 1;
  const rangeEnd = Math.min(offset + downloads.length, total);

  return (
    <section aria-labelledby="downloaded-models-heading" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2
            id="downloaded-models-heading"
            className="text-balance text-lg font-semibold tracking-tight text-[#F8FAFC]"
          >
            Modelli scaricati
          </h2>
          <p className="mt-0.5 text-sm text-[#94A3B8]">
            Pesi scaricati e verificati pronti per l&apos;esecuzione locale.
          </p>
        </div>
        {hasDownloads ? (
          <Link
            to="/first-answer"
            className="inline-flex items-center gap-1.5 rounded-lg border border-borderSubtle bg-elevated px-3.5 py-2 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
          >
            <MessageSquare className="h-3.5 w-3.5 text-primaryBright" aria-hidden="true" />
            <span>Vai a Prima risposta</span>
          </Link>
        ) : null}
      </div>

      {status === 'loading' ? (
        <div className="rounded-2xl border border-borderSubtle bg-surface p-6 text-sm text-[#94A3B8]">
          Caricamento modelli scaricati…
        </div>
      ) : null}

      {status === 'error' ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-statusDanger/40 bg-statusDanger/10 p-6 text-sm text-statusDanger"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{errorMessage ?? 'Errore durante il caricamento dei modelli scaricati.'}</span>
          </div>
          <button
            type="button"
            onClick={() => void onRetry()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-borderSubtle bg-elevated px-3 py-1.5 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Riprova</span>
          </button>
        </div>
      ) : null}

      {status === 'ready' && downloads.length === 0 ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-borderSubtle bg-surface p-6 text-sm text-[#94A3B8]">
          <span>Nessun modello scaricato al momento.</span>
          <Link
            to="/setup"
            className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-3.5 py-2 text-xs font-medium text-white transition-colors hover:bg-primaryBright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
          >
            <span>Vai a Setup</span>
          </Link>
        </div>
      ) : null}

      {hasDownloads ? (
        <>
          <ul className="grid gap-3 md:grid-cols-2">
            {downloads.map((download) => (
              <DownloadedModelCard key={download.id} download={download} />
            ))}
          </ul>

          {hasPagination ? (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-borderSubtle bg-surface px-4 py-3 text-xs text-[#94A3B8]">
              <span className="font-mono tabular-nums">
                {rangeStart}–{rangeEnd} di {total}
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={offset === 0}
                  onClick={() => onPageChange(Math.max(0, offset - pageSize))}
                  className="rounded-lg border border-borderSubtle bg-elevated px-3 py-1.5 font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright disabled:opacity-50"
                >
                  Precedente
                </button>
                <button
                  type="button"
                  disabled={offset + downloads.length >= total}
                  onClick={() => onPageChange(offset + pageSize)}
                  className="rounded-lg border border-borderSubtle bg-elevated px-3 py-1.5 font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright disabled:opacity-50"
                >
                  Successiva
                </button>
              </div>
            </div>
          ) : null}
        </>
      ) : null}
    </section>
  );
}
