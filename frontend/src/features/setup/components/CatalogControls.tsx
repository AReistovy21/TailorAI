import { AlertCircle, RefreshCw, Search } from 'lucide-react';
import { type FormEvent, useEffect, useState } from 'react';
import { Badge } from '@/components/ui/badge';
import { useLanguage } from '@/lib/i18n';
import { formatCount } from '../format';
import type { AsyncStatus, CatalogMode, GatedFilter, ScanSummary } from '../hooks/useCatalogBrowser';
import type { Family, FamilyId, KvBits } from '../schemas';

export interface CatalogControlsProps {
  families: Family[];
  familiesStatus: AsyncStatus;
  familiesError: string | null;
  selectedFamily: FamilyId | null;
  onSelectFamily: (family: FamilyId) => void;
  onRetryFamilies: () => Promise<void>;

  mode: CatalogMode;
  onModeChange: (mode: CatalogMode) => void;

  context: number;
  kvBits: KvBits;
  onApplyRunnableParams: (context: number, kvBits: KvBits) => void;
  scanSummary: ScanSummary | null;

  searchQuery: string;
  gatedFilter: GatedFilter;
  onApplyCatalogFilters: (q: string, gated: GatedFilter) => void;
}

const KV_BITS_OPTIONS: KvBits[] = [4, 8, 16, 32];

const FAMILY_DOT_CLASSES: Record<FamilyId, string> = {
  bert: 'bg-glowIndigo',
  llm: 'bg-accent',
  embedding: 'bg-warn',
  mdl: 'bg-ok',
};

export function CatalogControls({
  families,
  familiesStatus,
  familiesError,
  selectedFamily,
  onSelectFamily,
  onRetryFamilies,
  mode,
  onModeChange,
  context,
  kvBits,
  onApplyRunnableParams,
  scanSummary,
  searchQuery,
  gatedFilter,
  onApplyCatalogFilters,
}: CatalogControlsProps) {
  const { language, t } = useLanguage();
  const [draftContext, setDraftContext] = useState<string>(String(context));
  const [draftKvBits, setDraftKvBits] = useState<KvBits>(kvBits);
  const [draftQuery, setDraftQuery] = useState<string>(searchQuery);
  const [draftGated, setDraftGated] = useState<GatedFilter>(gatedFilter);
  const [hasContextError, setHasContextError] = useState(false);

  useEffect(() => {
    setDraftContext(String(context));
    setDraftKvBits(kvBits);
  }, [context, kvBits]);

  useEffect(() => {
    setDraftQuery(searchQuery);
    setDraftGated(gatedFilter);
  }, [searchQuery, gatedFilter]);

  const handleRunnableSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const parsed = Number.parseInt(draftContext, 10);
    if (!Number.isFinite(parsed) || parsed < 1 || parsed > 10_000_000) {
      setHasContextError(true);
      return;
    }
    setHasContextError(false);
    onApplyRunnableParams(parsed, draftKvBits);
  };

  const handleCatalogSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (mode !== 'catalog') {
      onModeChange('catalog');
    }
    onApplyCatalogFilters(draftQuery, draftGated);
  };

  return (
    <div className="space-y-3 rounded-panel border border-border bg-surface p-4">
      {familiesStatus === 'error' ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-field border border-bannerErrorBorder bg-bannerErrorBg p-3.5 text-sm text-bannerErrorTitle"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <span>{familiesError ?? t.setup.familiesErrorFallback}</span>
          </div>
          <button
            type="button"
            onClick={() => void onRetryFamilies()}
            className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.common.retry}</span>
          </button>
        </div>
      ) : null}

      <div className="flex flex-wrap items-center gap-3">
        <form onSubmit={handleCatalogSubmit} className="relative min-w-[240px] flex-1">
          <label htmlFor="catalog-search" className="sr-only">
            {t.setup.searchLabel}
          </label>
          <Search
            className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted"
            aria-hidden="true"
          />
          <input
            id="catalog-search"
            name="q"
            type="text"
            maxLength={100}
            autoComplete="off"
            spellCheck={false}
            placeholder={t.setup.searchPlaceholder}
            value={draftQuery}
            onChange={(event) => setDraftQuery(event.target.value)}
            className="w-full rounded-field border border-border bg-page py-2 pl-10 pr-20 text-[13px] text-ink placeholder:text-faint transition-colors focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/30"
          />
          <button
            type="submit"
            className="absolute right-2 top-1/2 -translate-y-1/2 rounded-control border border-borderRaised bg-raised px-2.5 py-1 text-[11px] font-medium text-muted transition-colors hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {t.setup.searchButton}
          </button>
        </form>

        <div
          role="group"
          aria-label={t.setup.familyGroupLabel}
          className="flex flex-wrap items-center gap-1.5"
        >
          <span className="mr-1 text-xs text-muted">{t.setup.familyHeading}</span>
          {familiesStatus === 'loading' ? (
            <span className="text-xs text-muted">{t.common.loading}</span>
          ) : (
            families.map((family) => {
              const isSelected = selectedFamily === family.id;
              return (
                <button
                  key={family.id}
                  type="button"
                  aria-pressed={isSelected}
                  onClick={() => onSelectFamily(family.id)}
                  className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                    isSelected
                      ? 'border-accent/50 bg-raised text-ink'
                      : 'border-border bg-page text-muted hover:border-borderRaised hover:text-ink'
                  }`}
                >
                  <span
                    aria-hidden="true"
                    className={`h-1.5 w-1.5 rounded-full ${FAMILY_DOT_CLASSES[family.id]}`}
                  />
                  <span translate="no">{family.label}</span>
                </button>
              );
            })
          )}
        </div>

        <div
          role="group"
          aria-label={t.setup.catalogModeLabel}
          className="ml-auto inline-flex rounded-full border border-border bg-page p-0.5"
        >
          <button
            type="button"
            aria-pressed={mode === 'runnable'}
            onClick={() => onModeChange('runnable')}
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
              mode === 'runnable'
                ? 'border border-warn/40 bg-bannerWarnBg text-bannerWarnTitle'
                : 'text-muted hover:text-ink'
            }`}
          >
            <span
              aria-hidden="true"
              className={`h-1.5 w-1.5 rounded-full ${mode === 'runnable' ? 'bg-warn' : 'bg-faint'}`}
            />
            <span>{t.setup.inferenceAvailable}</span>
          </button>
          <button
            type="button"
            aria-pressed={mode === 'catalog'}
            onClick={() => onModeChange('catalog')}
            className={`rounded-full px-3 py-1 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
              mode === 'catalog' ? 'bg-raised text-ink' : 'text-muted hover:text-ink'
            }`}
          >
            {t.setup.fullCatalog}
          </button>
        </div>
      </div>

      {selectedFamily ? (
        <div className="flex flex-wrap items-end justify-between gap-3 border-t border-border pt-3">
          {mode === 'runnable' ? (
            <form onSubmit={handleRunnableSubmit} className="flex flex-wrap items-end gap-3">
              <div>
                <label
                  htmlFor="runnable-context"
                  className="block text-[11.5px] font-medium text-muted"
                >
                  {t.setup.contextTokensLabel}
                </label>
                <input
                  id="runnable-context"
                  name="runnableContext"
                  type="number"
                  inputMode="numeric"
                  min={1}
                  max={10000000}
                  autoComplete="off"
                  value={draftContext}
                  onChange={(event) => setDraftContext(event.target.value)}
                  className="mt-1 w-32 rounded-control border border-border bg-page px-2.5 py-1.5 font-mono text-xs tabular-nums text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/30"
                />
                {hasContextError ? (
                  <p className="mt-1 text-xs text-danger">{t.setup.contextRangeError}</p>
                ) : null}
              </div>

              <div>
                <label
                  htmlFor="runnable-kv-bits"
                  className="block text-[11.5px] font-medium text-muted"
                >
                  {t.setup.kvCacheLabel}
                </label>
                <select
                  id="runnable-kv-bits"
                  name="runnableKvBits"
                  value={draftKvBits}
                  onChange={(event) => setDraftKvBits(Number(event.target.value) as KvBits)}
                  className="mt-1 rounded-control border border-border bg-page px-2.5 py-1.5 font-mono text-xs tabular-nums text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/30"
                >
                  {KV_BITS_OPTIONS.map((bits) => (
                    <option key={bits} value={bits}>
                      {bits} {t.setup.bitUnit}
                    </option>
                  ))}
                </select>
              </div>

              <button
                type="submit"
                className="rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                {t.setup.updateEstimates}
              </button>
            </form>
          ) : (
            <form onSubmit={handleCatalogSubmit} className="flex flex-wrap items-end gap-3">
              <div>
                <label
                  htmlFor="catalog-gated"
                  className="block text-[11.5px] font-medium text-muted"
                >
                  {t.setup.accessFilterLabel}
                </label>
                <select
                  id="catalog-gated"
                  name="gated"
                  value={draftGated}
                  onChange={(event) => {
                    const nextGated = event.target.value as GatedFilter;
                    setDraftGated(nextGated);
                    onApplyCatalogFilters(draftQuery, nextGated);
                  }}
                  className="mt-1 rounded-control border border-border bg-page px-2.5 py-1.5 text-xs text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/30"
                >
                  <option value="all">{t.setup.allModels}</option>
                  <option value="false">{t.setup.openOnly}</option>
                  <option value="true">{t.setup.gatedOnly}</option>
                </select>
              </div>
            </form>
          )}

          {mode === 'runnable' && scanSummary ? (
            <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
              <Badge variant="neutral" className="font-mono tabular-nums">
                {formatCount(scanSummary.scanned, language)} {t.setup.scannedSuffix}
              </Badge>
              <Badge variant="info" className="font-mono tabular-nums">
                {formatCount(scanSummary.total, language)} {t.setup.compatibleSuffix}
              </Badge>
              <Badge variant="neutral" className="font-mono tabular-nums">
                {formatCount(scanSummary.skipped, language)} {t.setup.skippedSuffix}
              </Badge>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
