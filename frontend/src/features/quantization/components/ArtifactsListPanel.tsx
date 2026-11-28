import { AlertCircle, Check, Copy, RefreshCw } from 'lucide-react';
import { useState } from 'react';
import { useLanguage } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import {
  formatArtifactDate,
  formatArtifactDisplayName,
  formatBytes,
  shortenHashCompact,
} from '../format';
import type { ArtifactsErrorState, ArtifactsLoadStatus } from '../hooks/useArtifacts';
import type { Artifact } from '../schemas';
import { GLASS_INSET_CLASS, GlassPanel } from '@/components/ui/GlassPanel';

export interface ArtifactsListPanelProps {
  artifacts: Artifact[];
  total: number;
  offset: number;
  pageSize: number;
  status: ArtifactsLoadStatus;
  isRefreshing?: boolean;
  error: ArtifactsErrorState | null;
  highlightedArtifactId?: string | null;
  onPageChange: (nextOffset: number) => void;
  onRetry: () => Promise<void>;
}

function ArtifactRow({
  artifact,
  isHighlighted,
}: {
  artifact: Artifact;
  isHighlighted: boolean;
}) {
  const { language, t } = useLanguage();
  const [copied, setCopied] = useState(false);

  const handleCopyHash = async () => {
    try {
      await navigator.clipboard?.writeText(artifact.sha256);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  };

  return (
    <li
      id={`artifact-${artifact.id}`}
      className={cn(
        GLASS_INSET_CLASS,
        'grid grid-cols-1 gap-2 px-4 py-3 xl:grid-cols-12 xl:items-center',
        isHighlighted && 'border-accent/80 ring-1 ring-accent/40',
      )}
    >
      <div className="min-w-0 xl:col-span-6">
        <div className="flex min-w-0 items-center gap-2">
          <p translate="no" className="truncate text-xs font-semibold text-ink">
            {formatArtifactDisplayName(
              artifact.sourceModel,
              artifact.format,
              artifact.method,
              artifact.isFolder,
            )}
          </p>
          {artifact.isFolder ? (
            <span className="shrink-0 rounded-full border border-[#2D364D] bg-[#181D2A] px-2 py-0.5 text-[10.5px] font-medium text-ink/80">
              {t.quantization.artifactFolderBadge}
            </span>
          ) : null}
        </div>
        <div className="mt-1 flex flex-wrap items-center gap-1.5 text-[11px] text-muted">
          <span>
            {artifact.isFolder
              ? t.quantization.artifactManifestSha256Label
              : t.quantization.artifactSha256Label}
          </span>
          <code translate="no" title={artifact.sha256} className="font-mono text-ink/80">
            {shortenHashCompact(artifact.sha256, t)}
          </code>
          <span aria-hidden="true">·</span>
          <span className="truncate" translate="no">
            {t.quantization.artifactFromPrefix} {artifact.sourceModel}
          </span>
          <span aria-hidden="true">·</span>
          <button
            type="button"
            title={`${t.quantization.copyHashAria} (${artifact.format})`}
            onClick={() => void handleCopyHash()}
            className="inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded px-1 py-0.5 text-[11px] font-medium text-accent transition-colors hover:bg-accent/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {copied ? (
              <Check className="h-3 w-3" aria-hidden="true" />
            ) : (
              <Copy className="h-3 w-3" aria-hidden="true" />
            )}
            <span>{copied ? t.quantization.copiedHashButton : t.quantization.copyHashButton}</span>
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 xl:contents">
        <div className="xl:col-span-2">
          <span translate="no" className="font-mono text-xs font-medium text-accent">
            {artifact.format}
          </span>
        </div>

        <div className="font-mono text-xs tabular-nums text-ink xl:col-span-2">
          {formatBytes(artifact.sizeBytes, language, t)}
        </div>

        <div className="text-xs tabular-nums text-muted xl:col-span-2 xl:text-right">
          {formatArtifactDate(artifact.createdAt, language, t)}
        </div>
      </div>
    </li>
  );
}

export function ArtifactsListPanel({
  artifacts,
  total,
  offset,
  pageSize,
  status,
  isRefreshing = false,
  error,
  highlightedArtifactId = null,
  onPageChange,
  onRetry,
}: ArtifactsListPanelProps) {
  const { t } = useLanguage();
  const hasArtifacts = status === 'ready' && artifacts.length > 0;
  const rangeStart = offset + 1;
  const rangeEnd = Math.min(offset + artifacts.length, total);

  return (
    <GlassPanel
      id="quant-artifacts-panel"
      aria-labelledby="quant-artifacts-heading"
      aria-busy={status === 'loading' || isRefreshing}
      className="space-y-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2
            id="quant-artifacts-heading"
            className="text-[17px] font-semibold tracking-tight text-ink"
          >
            {t.quantization.artifactsHeading}
          </h2>
          <p className="mt-0.5 text-xs text-muted">{t.quantization.artifactsSubtitle}</p>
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

      {status === 'loading' ? (
        <div className={cn(GLASS_INSET_CLASS, 'p-4 text-xs text-muted')}>
          {t.quantization.artifactsLoading}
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

      {status === 'ready' && artifacts.length === 0 ? (
        <div className="space-y-1 py-2">
          <p className="text-sm font-semibold text-ink">{t.quantization.artifactsEmptyTitle}</p>
          <p className="text-xs text-muted">{t.quantization.artifactsEmpty}</p>
        </div>
      ) : null}

      {hasArtifacts ? (
        <>
          <div className="hidden grid-cols-12 px-4 text-[11px] font-medium text-faint xl:grid">
            <span className="col-span-6">{t.quantization.artifactColFile}</span>
            <span className="col-span-2">{t.quantization.artifactColFormat}</span>
            <span className="col-span-2">{t.quantization.artifactColSize}</span>
            <span className="col-span-2 text-right">{t.quantization.artifactColCreated}</span>
          </div>

          <ul className="space-y-2.5">
            {artifacts.map((artifact) => (
              <ArtifactRow
                key={artifact.id}
                artifact={artifact}
                isHighlighted={highlightedArtifactId === artifact.id}
              />
            ))}
          </ul>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1 text-xs text-muted">
            <span className="font-mono tabular-nums">
              {rangeStart}–{rangeEnd} {t.quantization.rangeOf} {total}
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
                disabled={offset + artifacts.length >= total}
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
