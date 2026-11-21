import { useEffect, useState, type FormEvent } from 'react';
import { Badge } from '@/components/ui/badge';
import type { CatalogMode, GatedFilter, ScanSummary } from '../hooks/useCatalogBrowser';
import type { KvBits } from '../schemas';

export interface CatalogControlsProps {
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

export function CatalogControls({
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
  const [draftContext, setDraftContext] = useState<string>(String(context));
  const [draftKvBits, setDraftKvBits] = useState<KvBits>(kvBits);
  const [draftQuery, setDraftQuery] = useState<string>(searchQuery);
  const [draftGated, setDraftGated] = useState<GatedFilter>(gatedFilter);
  const [contextError, setContextError] = useState<string | null>(null);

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
      setContextError('Inserisci un valore compreso tra 1 e 10.000.000 token.');
      return;
    }
    setContextError(null);
    onApplyRunnableParams(parsed, draftKvBits);
  };

  const handleCatalogSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onApplyCatalogFilters(draftQuery, draftGated);
  };

  return (
    <div className="space-y-4 rounded-2xl border border-borderSubtle bg-surface p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          role="group"
          aria-label="Modalità catalogo"
          className="inline-flex rounded-full border border-borderSubtle bg-elevated p-1"
        >
          <button
            type="button"
            aria-pressed={mode === 'runnable'}
            onClick={() => onModeChange('runnable')}
            className={`rounded-full px-3.5 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright ${
              mode === 'runnable'
                ? 'bg-primary text-white'
                : 'text-[#94A3B8] hover:text-[#F8FAFC]'
            }`}
          >
            Compatibili con questa macchina
          </button>
          <button
            type="button"
            aria-pressed={mode === 'catalog'}
            onClick={() => onModeChange('catalog')}
            className={`rounded-full px-3.5 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright ${
              mode === 'catalog'
                ? 'bg-primary text-white'
                : 'text-[#94A3B8] hover:text-[#F8FAFC]'
            }`}
          >
            Catalogo completo
          </button>
        </div>

        {mode === 'runnable' && scanSummary ? (
          <div className="flex flex-wrap items-center gap-2 text-xs text-[#94A3B8]">
            <Badge variant="neutral" className="font-mono tabular-nums">
              {scanSummary.scanned} esaminati
            </Badge>
            <Badge variant="info" className="font-mono tabular-nums">
              {scanSummary.total} compatibili
            </Badge>
            <Badge variant="neutral" className="font-mono tabular-nums">
              {scanSummary.skipped} non valutabili
            </Badge>
          </div>
        ) : null}
      </div>

      {mode === 'runnable' ? (
        <form onSubmit={handleRunnableSubmit} className="grid gap-3 sm:grid-cols-3 sm:items-end">
          <div>
            <label
              htmlFor="runnable-context"
              className="block text-xs font-medium text-[#94A3B8]"
            >
              Contesto (token)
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
              className="mt-1.5 w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 font-mono text-xs tabular-nums text-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
            />
            {contextError ? (
              <p className="mt-1 text-xs text-statusDanger">{contextError}</p>
            ) : null}
          </div>

          <div>
            <label
              htmlFor="runnable-kv-bits"
              className="block text-xs font-medium text-[#94A3B8]"
            >
              Precisione cache KV
            </label>
            <select
              id="runnable-kv-bits"
              name="runnableKvBits"
              value={draftKvBits}
              onChange={(event) => setDraftKvBits(Number(event.target.value) as KvBits)}
              className="mt-1.5 w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 font-mono text-xs tabular-nums text-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
            >
              {KV_BITS_OPTIONS.map((bits) => (
                <option key={bits} value={bits}>
                  {bits} bit
                </option>
              ))}
            </select>
          </div>

          <div>
            <button
              type="submit"
              className="w-full rounded-lg border border-borderSubtle bg-elevated px-4 py-2 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright sm:w-auto"
            >
              Aggiorna filtro
            </button>
          </div>
        </form>
      ) : (
        <form onSubmit={handleCatalogSubmit} className="grid gap-3 sm:grid-cols-3 sm:items-end">
          <div>
            <label
              htmlFor="catalog-search"
              className="block text-xs font-medium text-[#94A3B8]"
            >
              Cerca modello
            </label>
            <input
              id="catalog-search"
              name="q"
              type="text"
              maxLength={100}
              autoComplete="off"
              spellCheck={false}
              placeholder="Es. Qwen/Qwen3…"
              value={draftQuery}
              onChange={(event) => setDraftQuery(event.target.value)}
              className="mt-1.5 w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 text-xs text-[#F8FAFC] placeholder:text-[#64748B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
            />
          </div>

          <div>
            <label
              htmlFor="catalog-gated"
              className="block text-xs font-medium text-[#94A3B8]"
            >
              Filtro accesso
            </label>
            <select
              id="catalog-gated"
              name="gated"
              value={draftGated}
              onChange={(event) => setDraftGated(event.target.value as GatedFilter)}
              className="mt-1.5 w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 text-xs text-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
            >
              <option value="all">Tutti i modelli</option>
              <option value="false">Solo aperti</option>
              <option value="true">Solo accesso riservato</option>
            </select>
          </div>

          <div>
            <button
              type="submit"
              className="w-full rounded-lg bg-primary px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-primaryBright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright sm:w-auto"
            >
              Cerca
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
