import { AlertCircle, ChevronLeft, ChevronRight, Download, Heart, Lock, RefreshCw } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Badge } from '@/components/ui/badge';
import { useLanguage } from '@/lib/i18n';
import {
  describeVerdict,
  formatBytes,
  formatCount,
  formatDate,
  formatFitVerdictSummary,
  formatTokensPerSecond,
} from '../format';
import {
  type AsyncStatus,
  CATALOG_PAGE_SIZE,
  type CatalogMode,
  RUNNABLE_PAGE_SIZE,
} from '../hooks/useCatalogBrowser';
import type { CatalogModel, FitEstimate, FitVerdict, RunnableModel } from '../schemas';

export interface ModelListSectionProps {
  mode: CatalogMode;
  status: AsyncStatus;
  errorMessage: string | null;
  runnableModels: RunnableModel[];
  catalogModels: CatalogModel[];
  offset: number;
  catalogTotal: number;
  onPageChange: (nextOffset: number) => void;
  onRetry: () => Promise<void>;
}

const VERDICT_BAR_CLASSES: Record<FitVerdict, string> = {
  all_gpu: 'bg-ok',
  hybrid: 'bg-accent',
  too_big: 'bg-danger',
  unknown: 'bg-warn',
};

function computeRealBarWidth(fit: FitEstimate): number | null {
  switch (fit.verdict) {
    case 'unknown':
      return null;
    case 'all_gpu':
      return 100;
    case 'too_big':
      return 0;
    case 'hybrid':
      if (fit.totalLayers <= 0) {
        return 0;
      }
      return Math.max(0, Math.min(100, (fit.gpuLayers / fit.totalLayers) * 100));
  }
}

function ModelCardHeader({ model }: { model: CatalogModel }) {
  const { language, t } = useLanguage();

  return (
    <div className="flex items-start justify-between gap-3">
      <div className="flex min-w-0 items-start gap-3">
        <div
          aria-hidden="true"
          className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-glowIndigo/20 text-xs font-semibold text-glowIndigo"
        >
          {model.id.charAt(0).toUpperCase()}
        </div>
        <div className="min-w-0">
          <h3 translate="no" className="truncate text-[14px] font-semibold text-ink">
            <Link
              to={`/setup/${model.id}`}
              className="hover:text-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {model.id}
            </Link>
          </h3>
          <p className="mt-0.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[12px] text-muted">
            <span>
              {t.setup.updatedPrefix} {formatDate(model.lastModified, language, t)}
            </span>
            <span className="inline-flex items-center gap-1 font-mono tabular-nums">
              <Download className="h-3 w-3" aria-hidden="true" />
              {formatCount(model.downloads, language)}
            </span>
            <span className="inline-flex items-center gap-1 font-mono tabular-nums">
              <Heart className="h-3 w-3" aria-hidden="true" />
              {formatCount(model.likes, language)}
            </span>
          </p>
        </div>
      </div>

      <div className="flex shrink-0 flex-wrap items-center gap-1.5">
        {model.license ? (
          <Badge translate="no" variant="neutral">
            {model.license}
          </Badge>
        ) : null}
        {model.gated ? (
          <Badge variant="warning">
            <Lock className="h-3 w-3" aria-hidden="true" />
            <span>{t.setup.gatedBadge}</span>
          </Badge>
        ) : null}
      </div>
    </div>
  );
}

function RunnableModelCard({ model }: { model: RunnableModel }) {
  const { language, t } = useLanguage();
  const verdictMeta = describeVerdict(model.fit.verdict, t);
  const verdictSummary = formatFitVerdictSummary(model.fit, t);
  const barWidth = computeRealBarWidth(model.fit);

  return (
    <article className="flex flex-col justify-between rounded-panel border border-border bg-surface p-5 transition-colors hover:border-borderRaised">
      <div>
        <ModelCardHeader model={model} />

        <div className="mt-4 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="font-mono font-semibold tabular-nums text-ink">
              {verdictSummary}
            </span>
            <Badge variant={verdictMeta.variant}>{verdictMeta.label}</Badge>
          </div>

          {barWidth !== null ? (
            <div
              data-testid="fit-verdict-bar"
              aria-hidden="true"
              className="h-1.5 w-full overflow-hidden rounded-full bg-page"
            >
              <div
                className={`h-full rounded-full ${VERDICT_BAR_CLASSES[model.fit.verdict]}`}
                style={{ width: `${barWidth}%` }}
              />
            </div>
          ) : null}

          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 pt-1 font-mono text-[11.5px] tabular-nums text-muted">
            <span>
              {formatTokensPerSecond(model.fit.tokensPerSecond, language, t)}{' '}
              {t.setup.estimatedParen}
            </span>
            <span>
              {formatBytes(model.fit.requiredBytes, language, t)} {t.setup.ramVramLabel}
            </span>
            <span>
              {model.fit.gpuLayers}/{model.fit.totalLayers} {t.setup.gpuLayersShort}
            </span>
          </div>

          {model.fit.reason ? (
            <p className="rounded-control border border-bannerWarnBorder bg-bannerWarnBg px-2.5 py-1.5 text-[12px] text-bannerWarnTitle">
              {model.fit.reason}
            </p>
          ) : null}
        </div>
      </div>

      <div className="mt-4 flex items-center justify-between gap-3 border-t border-border pt-3">
        {model.weightFile ? (
          <span translate="no" className="min-w-0 truncate font-mono text-[11.5px] text-muted">
            {model.weightFile}
          </span>
        ) : (
          <span className="text-[11.5px] text-muted">
            {t.setup.contextShort} {formatCount(model.fit.context, language)} · {t.setup.kvShort}{' '}
            {model.fit.kvBits} {t.setup.bitUnit}
          </span>
        )}

        <Link
          to={`/setup/${model.id}`}
          className="shrink-0 rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          {t.setup.inspectAndDownload}
        </Link>
      </div>
    </article>
  );
}

function CatalogModelCard({ model }: { model: CatalogModel }) {
  const t = useLanguage().t;

  return (
    <article className="flex flex-col justify-between rounded-panel border border-border bg-surface p-5 transition-colors hover:border-borderRaised">
      <ModelCardHeader model={model} />

      <div className="mt-4 flex items-center justify-between gap-3 border-t border-border pt-3">
        <span className="text-[12px] text-muted">
          {model.gated ? t.setup.gatedRepoHint : t.setup.openRepoHint}
        </span>

        <Link
          to={`/setup/${model.id}`}
          className="shrink-0 rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          {t.setup.inspectAndDownload}
        </Link>
      </div>
    </article>
  );
}

export function ModelListSection({
  mode,
  status,
  errorMessage,
  runnableModels,
  catalogModels,
  offset,
  catalogTotal,
  onPageChange,
  onRetry,
}: ModelListSectionProps) {
  const { language, t } = useLanguage();
  const pageSize = mode === 'runnable' ? RUNNABLE_PAGE_SIZE : CATALOG_PAGE_SIZE;
  const itemsCount = mode === 'runnable' ? runnableModels.length : catalogModels.length;
  const canPrev = offset > 0;
  const canNext =
    mode === 'catalog'
      ? offset + pageSize < catalogTotal
      : offset + pageSize <= 100 && itemsCount > 0;

  return (
    <section aria-labelledby="setup-models-heading" className="space-y-4">
      <h2 id="setup-models-heading" className="sr-only">
        {mode === 'runnable'
          ? t.setup.modelsListRunnableHeading
          : t.setup.modelsListCatalogHeading}
      </h2>

      {status === 'loading' ? (
        <div className="rounded-panel border border-border bg-surface p-6 text-sm text-muted">
          {t.setup.modelsLoading}
        </div>
      ) : null}

      {status === 'error' ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-panel border border-bannerErrorBorder bg-bannerErrorBg p-5 text-sm text-bannerErrorTitle"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <span>{errorMessage ?? t.setup.modelsErrorFallback}</span>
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

      {status === 'ready' && itemsCount === 0 ? (
        <div className="rounded-panel border border-border bg-surface p-6 text-sm text-muted">
          {mode === 'runnable' ? t.setup.emptyRunnable : t.setup.emptyCatalog}
        </div>
      ) : null}

      {status === 'ready' && mode === 'runnable' && runnableModels.length > 0 ? (
        <div className="grid gap-4 lg:grid-cols-2">
          {runnableModels.map((model) => (
            <RunnableModelCard key={model.id} model={model} />
          ))}
        </div>
      ) : null}

      {status === 'ready' && mode === 'catalog' && catalogModels.length > 0 ? (
        <div className="grid gap-4 lg:grid-cols-2">
          {catalogModels.map((model) => (
            <CatalogModelCard key={model.id} model={model} />
          ))}
        </div>
      ) : null}

      {status === 'ready' && (canPrev || canNext) && itemsCount > 0 ? (
        <div className="flex items-center justify-between gap-3 pt-1">
          <button
            type="button"
            disabled={!canPrev}
            onClick={() => onPageChange(Math.max(0, offset - pageSize))}
            className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-40"
          >
            <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.common.previous}</span>
          </button>
          <span className="font-mono text-xs tabular-nums text-muted">
            {t.setup.offsetPrefix} {formatCount(offset, language)}
          </span>
          <button
            type="button"
            disabled={!canNext}
            onClick={() => onPageChange(Math.min(100, offset + pageSize))}
            className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-40"
          >
            <span>{t.common.next}</span>
            <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      ) : null}
    </section>
  );
}
