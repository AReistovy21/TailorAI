import {
  AlertCircle,
  CheckCircle2,
  Download,
  FolderDown,
  Lock,
  ShieldCheck,
  X,
  XCircle,
} from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { Badge, type BadgeVariant } from '@/components/ui/badge';
import { Progress } from '@/components/ui/progress';
import type { ModelDownloadCreate, ModelDownloadRead } from '@/features/downloads/schemas';
import type { JobStatus } from '@/features/jobs/api';
import {
  describeVerdict,
  formatBytes,
  formatCount,
  formatParameters,
  formatTokensPerSecond,
} from '../format';
import type { DownloadLogEntry, DownloadPhase } from '../hooks/useModelDownload';
import type { InspectorStatus } from '../hooks/useModelInspector';
import type { FitEstimate, KvBits, ModelRequirements } from '../schemas';

export interface ModelInspectorPanelProps {
  selectedModelId: string | null;
  selectedModelGated: boolean;
  requirementsStatus: InspectorStatus;
  requirementsError: string | null;
  requirements: ModelRequirements | null;

  selectedWeightFile: string;
  onWeightFileChange: (fileName: string) => void;
  context: number;
  onContextChange: (context: number) => void;
  kvBits: KvBits;
  onKvBitsChange: (kvBits: KvBits) => void;

  fitStatus: InspectorStatus;
  fitError: string | null;
  fitEstimate: FitEstimate | null;
  onRecalculateFit: (overrides?: {
    weightFile?: string;
    context?: number;
    kvBits?: KvBits;
  }) => Promise<void>;
  onClose: () => void;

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
}

const KV_BITS_OPTIONS: KvBits[] = [4, 8, 16, 32];

function resolveDownloadBadge(
  phase: DownloadPhase,
  status: JobStatus | null,
): { label: string; variant: BadgeVariant } {
  if (phase === 'cancelled' || status === 'cancelled') {
    return { label: 'Download annullato', variant: 'warning' };
  }
  if (phase === 'error' || status === 'failed') {
    return { label: 'Non riuscito', variant: 'danger' };
  }
  if (phase === 'succeeded' || status === 'succeeded') {
    return { label: 'Completato', variant: 'success' };
  }
  if (status === 'running') {
    return { label: 'In esecuzione', variant: 'info' };
  }
  return { label: 'In coda', variant: 'neutral' };
}

export function ModelInspectorPanel({
  selectedModelId,
  selectedModelGated,
  requirementsStatus,
  requirementsError,
  requirements,
  selectedWeightFile,
  onWeightFileChange,
  context,
  onContextChange,
  kvBits,
  onKvBitsChange,
  fitStatus,
  fitError,
  fitEstimate,
  onRecalculateFit,
  onClose,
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
}: ModelInspectorPanelProps) {
  const [contextError, setContextError] = useState<string | null>(null);

  if (!selectedModelId) {
    return null;
  }

  const handleEstimateSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!Number.isFinite(context) || context < 1 || context > 10_000_000) {
      setContextError('Inserisci un valore compreso tra 1 e 10.000.000 token.');
      return;
    }
    setContextError(null);
    void onRecalculateFit({ weightFile: selectedWeightFile, context, kvBits });
  };

  const isDownloadActive = downloadPhase === 'starting' || downloadPhase === 'streaming';
  const isFitUnknown = requirements?.fitStatus === 'unknown';
  const canStartDownload =
    Boolean(selectedWeightFile) &&
    requirementsStatus === 'ready' &&
    !isDownloadActive;
  const canCancelDownload =
    downloadPhase === 'streaming' &&
    (downloadStatus === 'queued' || downloadStatus === 'running') &&
    !isCancelling;

  // A folder engine (transformers, vLLM) loads the whole safetensors repo, AWQ/GPTQ/FP8 included.
  const canDownloadFolder =
    requirements?.weightFiles.some((file) => file.format === 'safetensors') ?? false;
  const isFolderResult = downloadResult?.kind === 'folder';

  const downloadBadge = resolveDownloadBadge(downloadPhase, downloadStatus);
  const clampedProgress = Math.min(100, Math.max(0, Math.round(downloadProgress)));

  return (
    <section
      aria-label="Requisiti e download"
      className="space-y-6 rounded-2xl border border-borderSubtle bg-surface p-6"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h2 translate="no" className="truncate text-lg font-semibold text-[#F8FAFC]">
              {selectedModelId}
            </h2>
            {selectedModelGated ? (
              <Badge variant="warning">
                <Lock className="h-3 w-3" aria-hidden="true" />
                <span>Accesso riservato (HF_TOKEN)</span>
              </Badge>
            ) : null}
          </div>
          <p className="mt-1 text-xs text-[#94A3B8]">
            Requisiti letti da Hugging Face Hub, stima delle risorse e download con verifica SHA-256.
          </p>
        </div>

        <button
          type="button"
          aria-label="Chiudi dettagli modello"
          onClick={onClose}
          className="rounded-lg border border-borderSubtle bg-elevated p-1.5 text-[#94A3B8] transition-colors hover:border-borderHover hover:text-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      {selectedModelGated ? (
        <div className="rounded-xl border border-statusWarning/30 bg-statusWarning/10 p-3.5 text-xs text-amber-200">
          Questo repository è ad accesso riservato: assicurati che <span translate="no">HF_TOKEN</span> sia configurato sul server e che la licenza sia stata accettata su Hugging Face.
        </div>
      ) : null}

      {requirementsStatus === 'loading' ? (
        <div className="rounded-xl border border-borderSubtle bg-elevated p-4 text-sm text-[#94A3B8]">
          Lettura dei requisiti e dei file pesi dal repository…
        </div>
      ) : null}

      {requirementsStatus === 'error' ? (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-xl border border-statusDanger/40 bg-statusDanger/10 p-4 text-sm text-statusDanger"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{requirementsError ?? 'Impossibile leggere i requisiti del modello.'}</span>
        </div>
      ) : null}

      {requirementsStatus === 'ready' && requirements ? (
        <>
          <dl className="grid gap-3 sm:grid-cols-4">
            <div className="rounded-xl border border-borderSubtle bg-elevated p-3">
              <dt className="text-[11px] text-[#94A3B8]">Architettura</dt>
              <dd className="mt-1 font-mono text-xs font-semibold tabular-nums text-[#F8FAFC]">
                {requirements.numHiddenLayers !== null && requirements.numKeyValueHeads !== null
                  ? `${requirements.numHiddenLayers} layer · ${requirements.numKeyValueHeads} KV heads`
                  : '—'}
              </dd>
              <dd className="mt-0.5 font-mono text-[11px] tabular-nums text-[#64748B]">
                head_dim {requirements.headDim ?? '—'}
              </dd>
            </div>

            <div className="rounded-xl border border-borderSubtle bg-elevated p-3">
              <dt className="text-[11px] text-[#94A3B8]">Contesto massimo</dt>
              <dd className="mt-1 font-mono text-xs font-semibold tabular-nums text-[#F8FAFC]">
                {requirements.maxPositionEmbeddings !== null
                  ? `${formatCount(requirements.maxPositionEmbeddings)} token`
                  : '—'}
              </dd>
            </div>

            <div className="rounded-xl border border-borderSubtle bg-elevated p-3">
              <dt className="text-[11px] text-[#94A3B8]">Parametri</dt>
              <dd className="mt-1 font-mono text-xs font-semibold tabular-nums text-[#F8FAFC]">
                {formatParameters(requirements.totalParameters)}
              </dd>
              {requirements.isMoe ? (
                <dd className="mt-0.5 font-mono text-[11px] tabular-nums text-[#94A3B8]">
                  MoE: {formatParameters(requirements.activeParameters)} attivi ({requirements.expertsPerToken ?? '?'} / {requirements.numExperts ?? '?'})
                </dd>
              ) : null}
            </div>

            <div className="rounded-xl border border-borderSubtle bg-elevated p-3">
              <dt className="text-[11px] text-[#94A3B8]">File pesi disponibili</dt>
              <dd className="mt-1 font-mono text-xs font-semibold tabular-nums text-[#F8FAFC]">
                {requirements.weightFiles.length}
              </dd>
            </div>
          </dl>

          <form onSubmit={handleEstimateSubmit} className="grid gap-3 sm:grid-cols-4 sm:items-end">
            <div className="sm:col-span-2">
              <label
                htmlFor="inspector-weight-file"
                className="block text-xs font-medium text-[#94A3B8]"
              >
                File pesi
              </label>
              <select
                id="inspector-weight-file"
                name="weightFile"
                value={selectedWeightFile}
                onChange={(event) => onWeightFileChange(event.target.value)}
                className="mt-1.5 w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 font-mono text-xs text-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
              >
                {requirements.weightFiles.length === 0 ? (
                  <option value="">Nessun file pesi rilevato</option>
                ) : (
                  requirements.weightFiles.map((file) => (
                    <option key={file.name} value={file.name}>
                      {file.name} ({formatBytes(file.sizeBytes)})
                    </option>
                  ))
                )}
              </select>
            </div>

            {!isFitUnknown ? (
              <>
                <div>
                  <label
                    htmlFor="inspector-context"
                    className="block text-xs font-medium text-[#94A3B8]"
                  >
                    Contesto (token)
                  </label>
                  <input
                    id="inspector-context"
                    name="context"
                    type="number"
                    inputMode="numeric"
                    min={1}
                    max={10000000}
                    autoComplete="off"
                    value={context}
                    onChange={(event) => {
                      const next = Number.parseInt(event.target.value, 10);
                      onContextChange(Number.isFinite(next) ? next : 0);
                    }}
                    className="mt-1.5 w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 font-mono text-xs tabular-nums text-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
                  />
                  {contextError ? (
                    <p className="mt-1 text-xs text-statusDanger">{contextError}</p>
                  ) : null}
                </div>

                <div>
                  <label
                    htmlFor="inspector-kv-bits"
                    className="block text-xs font-medium text-[#94A3B8]"
                  >
                    Precisione cache KV
                  </label>
                  <select
                    id="inspector-kv-bits"
                    name="kvBits"
                    value={kvBits}
                    onChange={(event) => onKvBitsChange(Number(event.target.value) as KvBits)}
                    className="mt-1.5 w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 font-mono text-xs tabular-nums text-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
                  >
                    {KV_BITS_OPTIONS.map((bits) => (
                      <option key={bits} value={bits}>
                        {bits} bit
                      </option>
                    ))}
                  </select>
                </div>
              </>
            ) : null}

            <div className="sm:col-span-4 flex flex-wrap items-center gap-3">
              {!isFitUnknown ? (
                <button
                  type="submit"
                  className="inline-flex items-center rounded-lg border border-borderSubtle bg-elevated px-3.5 py-2 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
                >
                  Aggiorna stima
                </button>
              ) : null}

              <button
                type="button"
                disabled={!canStartDownload}
                onClick={() =>
                  void onStartDownload({ modelId: selectedModelId, fileName: selectedWeightFile })
                }
                className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-primaryBright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright disabled:opacity-50"
              >
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Scarica modello</span>
              </button>

              {canDownloadFolder ? (
                <button
                  type="button"
                  disabled={isDownloadActive}
                  onClick={() => void onStartDownload({ modelId: selectedModelId, kind: 'folder' })}
                  aria-describedby="inspector-folder-hint"
                  className="inline-flex items-center gap-1.5 rounded-lg border border-borderSubtle bg-elevated px-4 py-2 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright disabled:opacity-50"
                >
                  <FolderDown className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Scarica cartella</span>
                </button>
              ) : null}
              {canDownloadFolder ? (
                <p id="inspector-folder-hint" className="w-full text-xs text-[#64748B]">
                  La cartella (config, tokenizer e pesi safetensors) serve ai motori Transformers e
                  vLLM; il singolo file a llama.cpp.
                </p>
              ) : null}
            </div>
          </form>

          {requirements.weightFiles.length > 0 ? (
            <div className="space-y-2">
              <p className="text-xs font-medium text-[#94A3B8]">Elenco file pesi nel repository</p>
              <ul className="grid gap-2 sm:grid-cols-2">
                {requirements.weightFiles.map((file) => (
                  <li
                    key={file.name}
                    className="flex items-center justify-between gap-2 rounded-xl border border-borderSubtle bg-elevated px-3 py-2 text-xs"
                  >
                    <span translate="no" className="min-w-0 truncate font-mono text-[#F8FAFC]">
                      {file.name}
                    </span>
                    <div className="flex shrink-0 items-center gap-2">
                      <Badge translate="no" variant="neutral">
                        {file.format}
                      </Badge>
                      <span className="font-mono tabular-nums text-[#94A3B8]">
                        {formatBytes(file.sizeBytes)}
                      </span>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </>
      ) : null}

      {requirementsStatus === 'ready' && isFitUnknown ? (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-xl border border-statusWarning/30 bg-statusWarning/10 p-4 text-sm text-amber-200"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-statusWarning" aria-hidden="true" />
          <span>
            Stima non disponibile: il repository non ha config.json, quindi non sappiamo se il
            modello entra in memoria. Puoi comunque scaricarlo.
          </span>
        </div>
      ) : null}

      {!isFitUnknown && fitStatus === 'loading' ? (
        <div className="rounded-xl border border-borderSubtle bg-elevated p-4 text-sm text-[#94A3B8]">
          Calcolo della stima delle risorse…
        </div>
      ) : null}

      {!isFitUnknown && fitStatus === 'error' && fitError ? (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-xl border border-statusDanger/40 bg-statusDanger/10 p-4 text-sm text-statusDanger"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{fitError}</span>
        </div>
      ) : null}

      {!isFitUnknown && fitStatus === 'ready' && fitEstimate ? (
        <div className="space-y-3 rounded-xl border border-borderSubtle bg-elevated p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold text-[#F8FAFC]">
                Valutazione risorse (stimato)
              </span>
              <Badge variant={describeVerdict(fitEstimate.verdict).variant}>
                {describeVerdict(fitEstimate.verdict).label}
              </Badge>
              <Badge variant="neutral">Stimato</Badge>
            </div>
            <span className="font-mono text-xs tabular-nums text-[#94A3B8]">
              Contesto {formatCount(fitEstimate.context)} · KV {fitEstimate.kvBits} bit
            </span>
          </div>

          {fitEstimate.reason ? (
            <p className="text-xs text-statusWarning">{fitEstimate.reason}</p>
          ) : null}

          <dl className="grid gap-2.5 sm:grid-cols-3 lg:grid-cols-6">
            <div>
              <dt className="text-[11px] text-[#94A3B8]">Pesi (stimato)</dt>
              <dd className="mt-0.5 font-mono text-xs font-semibold tabular-nums text-[#F8FAFC]">
                {formatBytes(fitEstimate.weightBytes)}
              </dd>
            </div>
            <div>
              <dt className="text-[11px] text-[#94A3B8]">Cache KV (stimato)</dt>
              <dd className="mt-0.5 font-mono text-xs font-semibold tabular-nums text-[#F8FAFC]">
                {formatBytes(fitEstimate.kvCacheBytes)}
              </dd>
            </div>
            <div>
              <dt className="text-[11px] text-[#94A3B8]">Overhead motore</dt>
              <dd className="mt-0.5 font-mono text-xs font-semibold tabular-nums text-[#F8FAFC]">
                {formatBytes(fitEstimate.overheadBytes)}
              </dd>
            </div>
            <div>
              <dt className="text-[11px] text-[#94A3B8]">Totale richiesto (stimato)</dt>
              <dd className="mt-0.5 font-mono text-xs font-semibold tabular-nums text-[#F8FAFC]">
                {formatBytes(fitEstimate.requiredBytes)}
              </dd>
            </div>
            <div>
              <dt className="text-[11px] text-[#94A3B8]">Layer GPU (stimato)</dt>
              <dd className="mt-0.5 font-mono text-xs font-semibold tabular-nums text-[#F8FAFC]">
                {fitEstimate.gpuLayers} / {fitEstimate.totalLayers}
              </dd>
            </div>
            <div>
              <dt className="text-[11px] text-[#94A3B8]">Velocità (stimato)</dt>
              <dd className="mt-0.5 font-mono text-xs font-semibold tabular-nums text-[#F8FAFC]">
                {formatTokensPerSecond(fitEstimate.tokensPerSecond)}
              </dd>
            </div>
          </dl>
        </div>
      ) : null}

      {downloadPhase !== 'idle' ? (
        <div
          aria-live="polite"
          className="space-y-4 rounded-xl border border-borderSubtle bg-elevated p-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-[#F8FAFC]">Stato download</span>
              <Badge variant={downloadBadge.variant}>{downloadBadge.label}</Badge>
            </div>

            {canCancelDownload ? (
              <button
                type="button"
                onClick={() => void onCancelDownload()}
                className="inline-flex items-center gap-1.5 rounded-lg border border-statusDanger/40 bg-statusDanger/10 px-3 py-1.5 text-xs font-medium text-statusDanger transition-colors hover:bg-statusDanger/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
              >
                <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Annulla download</span>
              </button>
            ) : null}
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="text-[#94A3B8]">{downloadMessage ?? 'Avanzamento'}</span>
              <span className="font-mono font-semibold tabular-nums text-[#F8FAFC]">
                {clampedProgress}%
              </span>
            </div>
            <Progress
              value={clampedProgress}
              label="Avanzamento download modello"
              indicatorClassName={
                downloadPhase === 'error'
                  ? 'bg-statusDanger'
                  : downloadPhase === 'cancelled'
                    ? 'bg-statusWarning'
                    : downloadPhase === 'succeeded'
                      ? 'bg-statusSuccess'
                      : 'bg-primary'
              }
            />
          </div>

          {downloadError ? (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-xl border border-statusDanger/40 bg-statusDanger/10 p-3 text-xs text-statusDanger"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{downloadError}</span>
            </div>
          ) : null}

          {downloadPhase === 'succeeded' && downloadResult ? (
            <div className="rounded-xl border border-statusSuccess/30 bg-statusSuccess/10 p-3 text-xs text-emerald-200">
              <div className="flex items-center gap-2 font-medium text-[#F8FAFC]">
                <CheckCircle2 className="h-4 w-4 text-statusSuccess" aria-hidden="true" />
                <span>
                  {isFolderResult
                    ? 'Cartella scaricata e verificata'
                    : 'Download completato e verificato'}
                </span>
              </div>
              <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[#94A3B8]">
                <span className="inline-flex items-center gap-1">
                  <ShieldCheck className="h-3.5 w-3.5 text-statusSuccess" aria-hidden="true" />
                  <span>{isFolderResult ? 'SHA-256 del manifest:' : 'SHA-256:'}</span>
                </span>
                <span translate="no" className="break-all font-mono text-[#F8FAFC]">
                  {downloadResult.sha256 ?? 'Non disponibile'}
                </span>
                <span className="font-mono tabular-nums">
                  {formatBytes(downloadResult.sizeBytes)}
                </span>
              </div>
            </div>
          ) : null}

          {downloadLogs.length > 0 ? (
            <div className="space-y-1.5">
              <p className="text-xs font-medium text-[#94A3B8]">Log operazione</p>
              <ol className="max-h-40 space-y-1 overflow-y-auto rounded-lg border border-borderSubtle bg-canvas p-3 font-mono text-[11px] text-[#94A3B8]">
                {downloadLogs.map((entry) => (
                  <li key={entry.seq} className="break-words">
                    {entry.line}
                  </li>
                ))}
              </ol>
            </div>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
