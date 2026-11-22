import {
  AlertCircle,
  Check,
  Download,
  ExternalLink,
  FolderDown,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Progress } from '@/components/ui/progress';
import type { ModelDownloadCreate, ModelDownloadRead } from '@/features/downloads/schemas';
import type { JobStatus } from '@/features/jobs/api';
import { useLanguage } from '@/lib/i18n';
import { formatBytes } from '../format';
import type { DownloadLogEntry, DownloadPhase } from '../hooks/useModelDownload';
import type { InspectorStatus } from '../hooks/useModelInspector';
import type { ModelRequirements } from '../schemas';

export interface WeightDownloadBannerProps {
  modelId: string;
  isGated: boolean;
  requirementsStatus: InspectorStatus;
  requirements: ModelRequirements | null;
  selectedWeightFile: string;
  downloadPhase: DownloadPhase;
  downloadStatus: JobStatus | null;
  downloadProgress: number;
  downloadMessage: string | null;
  downloadLogs: DownloadLogEntry[];
  downloadError: string | null;
  downloadResult: ModelDownloadRead | null;
  isCancelling: boolean;
  onStartDownload: (request: ModelDownloadCreate) => Promise<void>;
  onCancelDownload: () => Promise<void>;
  onTryOnMachineClick: () => void;
}

export function WeightDownloadBanner({
  modelId,
  isGated,
  requirementsStatus,
  requirements,
  selectedWeightFile,
  downloadPhase,
  downloadStatus,
  downloadProgress,
  downloadMessage,
  downloadLogs,
  downloadError,
  downloadResult,
  isCancelling,
  onStartDownload,
  onCancelDownload,
  onTryOnMachineClick,
}: WeightDownloadBannerProps) {
  const { language, t } = useLanguage();
  const [showTokenCard, setShowTokenCard] = useState(true);

  const selectedFile = requirements?.weightFiles.find((f) => f.name === selectedWeightFile);
  const canDownloadFolder =
    requirements?.weightFiles.some((file) => file.format === 'safetensors') ?? false;
  const isDownloading = downloadPhase === 'starting' || downloadPhase === 'streaming';
  const isDone = downloadPhase === 'succeeded' && downloadResult !== null;
  const canStartDownload =
    !isGated &&
    Boolean(selectedWeightFile) &&
    requirementsStatus === 'ready' &&
    !isDownloading;
  const canCancel =
    downloadPhase === 'streaming' &&
    (downloadStatus === 'queued' || downloadStatus === 'running') &&
    !isCancelling;

  const clampedProgress = Math.min(100, Math.max(0, Math.round(downloadProgress)));
  const displayName = selectedWeightFile || modelId;

  if (isGated) {
    return (
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-panel border border-border bg-surface px-5 py-4">
          <div className="flex min-w-0 items-center gap-3.5">
            <div
              aria-hidden="true"
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-warn text-page"
            >
              <ShieldAlert className="h-5 w-5" />
            </div>
            <div className="min-w-0">
              <p translate="no" className="truncate text-[14px] font-semibold text-ink">
                {displayName}
              </p>
              <p className="text-[12.5px] text-warn">{t.setup.download.gatedSubtitle}</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled
              className="rounded-control bg-accent/40 px-4 py-2 text-xs font-semibold text-page opacity-60"
            >
              {t.setup.download.downloadButton}
            </button>
            <button
              type="button"
              onClick={() => setShowTokenCard((prev) => !prev)}
              className="rounded-control border border-borderRaised bg-raised px-3.5 py-2 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {t.setup.download.addHfTokenButton}
            </button>
          </div>
        </div>

        {showTokenCard ? (
          <section
            aria-label={t.setup.download.gatedDialogTitle}
            className="max-w-lg space-y-4 rounded-panel border border-border bg-surface p-5"
          >
            <div className="space-y-1">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-[15px] font-semibold text-ink">
                  {t.setup.download.gatedDialogTitle}
                </h2>
                <span className="rounded-full border border-bannerWarnBorder bg-bannerWarnBg px-2.5 py-0.5 text-[11px] font-medium text-bannerWarnTitle">
                  {t.setup.download.gatedUnavailableBadge}
                </span>
              </div>
              <p className="text-[12.5px] text-muted">{t.setup.download.gatedDescription}</p>
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="hf-token-placeholder"
                className="block text-[12px] font-medium text-muted"
              >
                {t.setup.download.accessTokenLabel}
              </label>
              <input
                id="hf-token-placeholder"
                type="password"
                disabled
                readOnly
                value=""
                placeholder="hf_••••••••••••••••••••••"
                className="w-full cursor-not-allowed rounded-field border border-border bg-page px-3.5 py-2.5 font-mono text-[13px] text-faint opacity-70"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <button
                type="button"
                disabled
                className="cursor-not-allowed rounded-control bg-accent/50 px-4 py-2 text-xs font-semibold text-page opacity-60"
              >
                {t.setup.download.saveAndDownloadButton}
              </button>
              <a
                href={`https://huggingface.co/${modelId}`}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3.5 py-2 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                <span>{t.setup.download.openLicensePageButton}</span>
                <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
              </a>
            </div>
          </section>
        ) : null}
      </div>
    );
  }

  if (isDownloading) {
    return (
      <div
        aria-live="polite"
        className="space-y-3 rounded-panel border border-border bg-surface px-5 py-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex min-w-0 flex-1 items-center gap-3.5">
            <div
              aria-hidden="true"
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-accent text-page"
            >
              <Download className="h-5 w-5" />
            </div>
            <div className="min-w-0 flex-1 space-y-2">
              <div>
                <p translate="no" className="truncate text-[14px] font-semibold text-ink">
                  {displayName}
                </p>
                <p className="font-mono text-[12px] tabular-nums text-accent">
                  {t.setup.download.downloadingPrefix} · {clampedProgress}%
                  {downloadMessage ? ` · ${downloadMessage}` : ''}
                </p>
              </div>
              <Progress value={clampedProgress} label={t.setup.download.progressLabel} />
            </div>
          </div>

          <button
            type="button"
            disabled={!canCancel}
            onClick={() => void onCancelDownload()}
            className="rounded-control border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-2 text-xs font-medium text-bannerErrorTitle transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            {isCancelling ? t.common.cancelling : t.common.cancel}
          </button>
        </div>

        {downloadLogs.length > 0 ? (
          <ol className="max-h-32 space-y-1 overflow-y-auto rounded-field border border-border bg-page p-3 font-mono text-[11px] text-muted">
            {downloadLogs.map((entry) => (
              <li key={entry.seq} className="break-words">
                {entry.line}
              </li>
            ))}
          </ol>
        ) : null}
      </div>
    );
  }

  if (isDone && downloadResult) {
    const isFolder = downloadResult.kind === 'folder';
    return (
      <div
        aria-live="polite"
        className="space-y-3 rounded-panel border border-border bg-surface px-5 py-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex min-w-0 items-center gap-3.5">
            <div
              aria-hidden="true"
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-ok text-page"
            >
              <Check className="h-5 w-5" />
            </div>
            <div className="min-w-0">
              <p translate="no" className="truncate text-[14px] font-semibold text-ink">
                {isFolder ? modelId : downloadResult.fileName || displayName}
              </p>
              <p className="text-[12.5px] text-ok">
                {t.setup.download.downloadedVerifiedPrefix} ·{' '}
                {formatBytes(downloadResult.sizeBytes, language, t)}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={onTryOnMachineClick}
              className="rounded-control bg-accent px-4 py-2 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {t.setup.download.tryOnMachineButton}
            </button>
            <Link
              to="/machines"
              className="rounded-control border border-borderRaised bg-raised px-3.5 py-2 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {t.setup.download.showInMachinesButton}
            </Link>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-field border border-border bg-page px-3.5 py-2 text-xs text-muted">
          <span className="inline-flex items-center gap-1.5 text-ok">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            <span>
              {isFolder ? t.setup.download.manifestSha256 : t.setup.download.sha256Label}
            </span>
          </span>
          <code translate="no" className="break-all font-mono text-ink">
            {downloadResult.sha256 ?? t.common.unavailable}
          </code>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-3 rounded-panel border border-border bg-surface px-5 py-4">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex min-w-0 items-center gap-3.5">
          <div
            aria-hidden="true"
            className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-accent text-page"
          >
            <Download className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <p translate="no" className="truncate text-[14px] font-semibold text-ink">
              {displayName}
            </p>
            <p className="text-[12.5px] text-ok">
              {t.setup.download.readyToDownload}
              {selectedFile
                ? ` · ${formatBytes(selectedFile.sizeBytes, language, t)} · ${selectedFile.format}`
                : ''}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={!canStartDownload}
            onClick={() =>
              void onStartDownload({ modelId, fileName: selectedWeightFile })
            }
            className="inline-flex items-center gap-1.5 rounded-control bg-accent px-4 py-2 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.setup.download.downloadButton}</span>
          </button>

          {canDownloadFolder ? (
            <button
              type="button"
              disabled={isDownloading || requirementsStatus !== 'ready'}
              onClick={() => void onStartDownload({ modelId, kind: 'folder' })}
              className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3.5 py-2 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
            >
              <FolderDown className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t.setup.download.downloadFolderButton}</span>
            </button>
          ) : null}
        </div>
      </div>

      {downloadPhase === 'cancelled' && downloadError ? (
        <div
          role="status"
          className="flex items-start gap-2 rounded-field border border-bannerWarnBorder bg-bannerWarnBg px-3.5 py-2.5 text-xs text-bannerWarnTitle"
        >
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warn" aria-hidden="true" />
          <span>{downloadError}</span>
        </div>
      ) : null}

      {downloadPhase === 'error' && downloadError ? (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-field border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-2.5 text-xs text-bannerErrorTitle"
        >
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-danger" aria-hidden="true" />
          <span>{downloadError}</span>
        </div>
      ) : null}
    </div>
  );
}
