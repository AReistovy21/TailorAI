import { AlertCircle, ChevronLeft, ChevronRight, Lock, RefreshCw } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import {
  describeVerdict,
  formatBytes,
  formatCount,
  formatDate,
  formatTokensPerSecond,
} from '../format';
import {
  type AsyncStatus,
  CATALOG_PAGE_SIZE,
  type CatalogMode,
  RUNNABLE_PAGE_SIZE,
} from '../hooks/useCatalogBrowser';
import type { SelectModelOptions } from '../hooks/useModelInspector';
import type { CatalogModel, KvBits, RunnableModel } from '../schemas';

export interface ModelListSectionProps {
  mode: CatalogMode;
  status: AsyncStatus;
  errorMessage: string | null;
  runnableModels: RunnableModel[];
  catalogModels: CatalogModel[];
  selectedModelId: string | null;
  context: number;
  kvBits: KvBits;
  offset: number;
  catalogTotal: number;
  onPageChange: (nextOffset: number) => void;
  onSelectModel: (options: SelectModelOptions) => Promise<void>;
  onRetry: () => Promise<void>;
}

function ModelCardHeader({
  model,
}: {
  model: CatalogModel;
}) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-2">
      <div className="min-w-0">
        <h3 translate="no" className="truncate text-sm font-semibold text-[#F8FAFC]">
          {model.id}
        </h3>
        <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-[#94A3B8]">
          <span className="font-mono tabular-nums">{formatCount(model.downloads)} download</span>
          <span className="font-mono tabular-nums">{formatCount(model.likes)} preferiti</span>
          <span>Aggiornato: {formatDate(model.lastModified)}</span>
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-1.5">
        {model.license ? (
          <Badge translate="no" variant="neutral">
            {model.license}
          </Badge>
        ) : (
          <Badge variant="neutral">Licenza non indicata</Badge>
        )}
        {model.gated ? (
          <Badge variant="warning">
            <Lock className="h-3 w-3" aria-hidden="true" />
            <span>Accesso riservato (HF_TOKEN)</span>
          </Badge>
        ) : null}
      </div>
    </div>
  );
}

function RunnableModelCard({
  model,
  isSelected,
  onSelect,
}: {
  model: RunnableModel;
  isSelected: boolean;
  onSelect: () => void;
}) {
  const verdictMeta = describeVerdict(model.fit.verdict);

  return (
    <article
      className={`rounded-2xl border bg-surface p-5 transition-colors ${
        isSelected ? 'border-primary' : 'border-borderSubtle'
      }`}
    >
      <ModelCardHeader model={model} />

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <Badge variant={verdictMeta.variant}>{verdictMeta.label}</Badge>
        <Badge variant="neutral">Stimato</Badge>
        {model.weightFile ? (
          <span translate="no" className="font-mono text-xs text-[#94A3B8]">
            {model.weightFile}
          </span>
        ) : null}
      </div>

      <dl className="mt-3 grid gap-2.5 sm:grid-cols-4">
        <div className="rounded-xl border border-borderSubtle bg-elevated p-3">
          <dt className="text-[11px] text-[#94A3B8]">Memoria richiesta (stimato)</dt>
          <dd className="mt-1 font-mono text-xs font-semibold tabular-nums text-[#F8FAFC]">
            {formatBytes(model.fit.requiredBytes)}
          </dd>
        </div>

        <div className="rounded-xl border border-borderSubtle bg-elevated p-3">
          <dt className="text-[11px] text-[#94A3B8]">Layer su GPU (stimato)</dt>
          <dd className="mt-1 font-mono text-xs font-semibold tabular-nums text-[#F8FAFC]">
            {model.fit.gpuLayers} / {model.fit.totalLayers}
          </dd>
        </div>

        <div className="rounded-xl border border-borderSubtle bg-elevated p-3">
          <dt className="text-[11px] text-[#94A3B8]">Velocità (stimato)</dt>
          <dd className="mt-1 font-mono text-xs font-semibold tabular-nums text-[#F8FAFC]">
            {formatTokensPerSecond(model.fit.tokensPerSecond)}
          </dd>
        </div>

        <div className="rounded-xl border border-borderSubtle bg-elevated p-3">
          <dt className="text-[11px] text-[#94A3B8]">Spazio disco</dt>
          <dd className="mt-1 text-xs font-semibold text-[#F8FAFC]">
            {model.fit.diskOk === true
              ? 'Sufficiente'
              : model.fit.diskOk === false
                ? 'Insufficiente'
                : 'Non disponibile'}
          </dd>
        </div>
      </dl>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
        {model.gated ? (
          <p className="text-xs text-statusWarning">
            Richiede <span translate="no">HF_TOKEN</span> configurato sul server e termini accettati su Hugging Face.
          </p>
        ) : (
          <span className="text-xs text-[#64748B]">
            Contesto {formatCount(model.fit.context)} token · KV {model.fit.kvBits} bit
          </span>
        )}

        <button
          type="button"
          onClick={onSelect}
          className="inline-flex items-center rounded-lg bg-primary px-3.5 py-2 text-xs font-medium text-white transition-colors hover:bg-primaryBright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
        >
          Dettagli e download
        </button>
      </div>
    </article>
  );
}

function CatalogModelCard({
  model,
  isSelected,
  onSelect,
}: {
  model: CatalogModel;
  isSelected: boolean;
  onSelect: () => void;
}) {
  return (
    <article
      className={`rounded-2xl border bg-surface p-5 transition-colors ${
        isSelected ? 'border-primary' : 'border-borderSubtle'
      }`}
    >
      <ModelCardHeader model={model} />

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
        {model.gated ? (
          <p className="text-xs text-statusWarning">
            Modello ad accesso riservato: richiede <span translate="no">HF_TOKEN</span> sul server.
          </p>
        ) : (
          <p className="text-xs text-[#94A3B8]">
            Apri i dettagli per verificare i file pesi e la stima delle risorse.
          </p>
        )}

        <button
          type="button"
          onClick={onSelect}
          className="inline-flex items-center rounded-lg bg-primary px-3.5 py-2 text-xs font-medium text-white transition-colors hover:bg-primaryBright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
        >
          Dettagli e download
        </button>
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
  selectedModelId,
  context,
  kvBits,
  offset,
  catalogTotal,
  onPageChange,
  onSelectModel,
  onRetry,
}: ModelListSectionProps) {
  const pageSize = mode === 'runnable' ? RUNNABLE_PAGE_SIZE : CATALOG_PAGE_SIZE;
  const itemsCount = mode === 'runnable' ? runnableModels.length : catalogModels.length;
  const canPrev = offset > 0;
  const canNext = mode === 'catalog' ? offset + pageSize < catalogTotal : offset + pageSize <= 100 && itemsCount > 0;

  return (
    <section aria-labelledby="setup-models-heading" className="space-y-4">
      <h2
        id="setup-models-heading"
        className="text-balance text-lg font-semibold tracking-tight text-[#F8FAFC]"
      >
        {mode === 'runnable' ? 'Modelli compatibili stimati' : 'Catalogo Hugging Face'}
      </h2>

      {status === 'loading' ? (
        <div className="rounded-2xl border border-borderSubtle bg-surface p-6 text-sm text-[#94A3B8]">
          Ricerca e valutazione dei modelli in corso…
        </div>
      ) : null}

      {status === 'error' ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-statusDanger/40 bg-statusDanger/10 p-6 text-sm text-statusDanger"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{errorMessage ?? 'Errore durante il caricamento dei modelli.'}</span>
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

      {status === 'ready' && itemsCount === 0 ? (
        <div className="rounded-2xl border border-borderSubtle bg-surface p-6 text-sm text-[#94A3B8]">
          {mode === 'runnable'
            ? 'Nessun modello compatibile trovato in questa pagina. Prova a passare al catalogo completo o a ridurre il contesto.'
            : 'Nessun modello trovato nel catalogo con i filtri selezionati.'}
        </div>
      ) : null}

      {status === 'ready' && mode === 'runnable' && runnableModels.length > 0 ? (
        <div className="space-y-3">
          {runnableModels.map((model) => (
            <RunnableModelCard
              key={model.id}
              model={model}
              isSelected={selectedModelId === model.id}
              onSelect={() =>
                void onSelectModel({
                  modelId: model.id,
                  initialWeightFile: model.weightFile,
                  initialFit: model.fit,
                  context,
                  kvBits,
                  gated: model.gated,
                })
              }
            />
          ))}
        </div>
      ) : null}

      {status === 'ready' && mode === 'catalog' && catalogModels.length > 0 ? (
        <div className="space-y-3">
          {catalogModels.map((model) => (
            <CatalogModelCard
              key={model.id}
              model={model}
              isSelected={selectedModelId === model.id}
              onSelect={() =>
                void onSelectModel({
                  modelId: model.id,
                  context,
                  kvBits,
                  gated: model.gated,
                })
              }
            />
          ))}
        </div>
      ) : null}

      {status === 'ready' && (canPrev || canNext) && itemsCount > 0 ? (
        <div className="flex items-center justify-between gap-3 pt-1">
          <button
            type="button"
            disabled={!canPrev}
            onClick={() => onPageChange(Math.max(0, offset - pageSize))}
            className="inline-flex items-center gap-1.5 rounded-lg border border-borderSubtle bg-elevated px-3 py-1.5 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright disabled:opacity-40"
          >
            <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Precedente</span>
          </button>
          <span className="font-mono text-xs tabular-nums text-[#94A3B8]">
            Offset {offset}
          </span>
          <button
            type="button"
            disabled={!canNext}
            onClick={() => onPageChange(Math.min(100, offset + pageSize))}
            className="inline-flex items-center gap-1.5 rounded-lg border border-borderSubtle bg-elevated px-3 py-1.5 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright disabled:opacity-40"
          >
            <span>Successivo</span>
            <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      ) : null}
    </section>
  );
}
