import { AlertCircle, Package, RefreshCw } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { useLanguage } from '@/lib/i18n';
import { formatArtifactDate, formatBytes, shortenSha256 } from '../format';
import type { ArtifactsErrorState, ArtifactsLoadStatus } from '../hooks/useArtifacts';
import type { Artifact } from '../schemas';

export interface ArtifactsListPanelProps {
  artifacts: Artifact[];
  total: number;
  offset: number;
  pageSize: number;
  status: ArtifactsLoadStatus;
  error: ArtifactsErrorState | null;
  onPageChange: (nextOffset: number) => void;
  onRetry: () => Promise<void>;
}

function ArtifactCard({ artifact }: { artifact: Artifact }) {
  const { language, t } = useLanguage();

  return (
    <li className="rounded-panel border border-border bg-surface p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <Package className="h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
            <h3 translate="no" className="truncate text-sm font-semibold text-ink">
              {artifact.sourceModel}
            </h3>
          </div>
          <p className="mt-1 text-[11.5px] text-muted">
            {t.quantization.artifactCreatedAtLabel}:{' '}
            <span className="font-mono tabular-nums text-ink">
              {formatArtifactDate(artifact.createdAt, language, t)}
            </span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <Badge translate="no" variant="info">
            {artifact.method}
          </Badge>
          <Badge translate="no" variant="neutral">
            {artifact.format}
          </Badge>
        </div>
      </div>

      <dl className="mt-3 grid grid-cols-3 gap-2 rounded-field border border-border bg-page p-3 text-xs">
        <div className="min-w-0">
          <dt className="text-muted">{t.quantization.artifactSizeLabel}</dt>
          <dd className="mt-1 font-mono font-medium tabular-nums text-ink">
            {formatBytes(artifact.sizeBytes, language, t)}
          </dd>
        </div>
        <div className="min-w-0">
          <dt className="text-muted">{t.quantization.artifactRecipeHashLabel}</dt>
          <dd className="mt-1 truncate">
            <code
              translate="no"
              title={artifact.recipeHash}
              className="font-mono font-medium tabular-nums text-ink"
            >
              {shortenSha256(artifact.recipeHash, t)}
            </code>
          </dd>
        </div>
        <div className="min-w-0">
          <dt className="text-muted">{t.quantization.artifactSha256Label}</dt>
          <dd className="mt-1 truncate">
            <code
              translate="no"
              title={artifact.sha256}
              className="font-mono font-medium tabular-nums text-ink"
            >
              {shortenSha256(artifact.sha256, t)}
            </code>
          </dd>
        </div>
      </dl>
    </li>
  );
}

export function ArtifactsListPanel({
  artifacts,
  total,
  offset,
  pageSize,
  status,
  error,
  onPageChange,
  onRetry,
}: ArtifactsListPanelProps) {
  const { t } = useLanguage();
  const hasArtifacts = status === 'ready' && artifacts.length > 0;
  const hasPagination = total > pageSize || offset > 0 || artifacts.length < total;
  const rangeStart = offset + 1;
  const rangeEnd = Math.min(offset + artifacts.length, total);

  return (
    <section aria-labelledby="quant-artifacts-heading" className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="quant-artifacts-heading" className="text-[15px] font-semibold text-ink">
            {t.quantization.artifactsHeading}
          </h2>
          <p className="mt-0.5 text-xs text-muted">{t.quantization.artifactsSubtitle}</p>
        </div>
        <button
          type="button"
          disabled={status === 'loading'}
          onClick={() => void onRetry()}
          className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{t.common.refresh}</span>
        </button>
      </div>

      {status === 'loading' ? (
        <div className="rounded-panel border border-border bg-surface p-6 text-xs text-muted">
          {t.quantization.artifactsLoading}
        </div>
      ) : null}

      {status === 'error' && error ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-panel border border-bannerErrorBorder bg-bannerErrorBg p-5 text-xs text-bannerErrorTitle"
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
            className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.common.retry}</span>
          </button>
        </div>
      ) : null}

      {status === 'ready' && artifacts.length === 0 ? (
        <div className="rounded-panel border border-border bg-surface p-6 text-xs text-muted">
          {t.quantization.artifactsEmpty}
        </div>
      ) : null}

      {hasArtifacts ? (
        <>
          <ul className="grid gap-3 sm:grid-cols-2">
            {artifacts.map((artifact) => (
              <ArtifactCard key={artifact.id} artifact={artifact} />
            ))}
          </ul>

          {hasPagination ? (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-panel border border-border bg-surface px-4 py-3 text-xs text-muted">
              <span className="font-mono tabular-nums">
                {rangeStart}–{rangeEnd} {t.quantization.rangeOf} {total}
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={offset === 0}
                  onClick={() => onPageChange(Math.max(0, offset - pageSize))}
                  className="rounded-control border border-borderRaised bg-raised px-3 py-1.5 font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
                >
                  {t.common.previous}
                </button>
                <button
                  type="button"
                  disabled={offset + artifacts.length >= total}
                  onClick={() => onPageChange(offset + pageSize)}
                  className="rounded-control border border-borderRaised bg-raised px-3 py-1.5 font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
                >
                  {t.common.next}
                </button>
              </div>
            </div>
          ) : null}
        </>
      ) : null}
    </section>
  );
}
