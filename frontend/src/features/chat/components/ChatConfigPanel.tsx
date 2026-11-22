import { Cpu, FolderDown, Play, Server, Square } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge } from '@/components/ui/badge';
import { buildModelFilePath, type ModelDownloadRead } from '@/features/downloads/schemas';
import { engineTakesFolder, installedEngineTakesFile } from '@/features/engines/format';
import type { InstalledEngine, RegisteredEngine } from '@/features/engines/schemas';
import {
  describeFitVerdict,
  formatBytes,
  formatTokensPerSecond,
} from '../format';
import type { FitLoadStatus } from '../hooks/useChatSetup';
import type { EngineSession, FitEstimate } from '../schemas';

export interface ChatConfigPanelProps {
  engines: RegisteredEngine[];
  installedEngines: InstalledEngine[];
  sessions: EngineSession[];
  /** Downloads the selected engine can load. */
  downloads: ModelDownloadRead[];
  /** Downloads loaded from the server, of any kind, and the server total. */
  loadedDownloadsCount: number;
  downloadsTotal: number;
  /** Every loaded download: the session panel filters it per installed engine. */
  sessionDownloads: ModelDownloadRead[];
  selectedEngineName: string;
  onSelectEngine: (name: string) => void;
  selectedEngine: RegisteredEngine | null;
  isServerEngine: boolean;
  isSelfServedEngine: boolean;
  selectedModelFile: string;
  onSelectModelFile: (modelFile: string) => void;
  modelName: string;
  onModelNameChange: (name: string) => void;
  modelNameError: string | null;
  fitStatus: FitLoadStatus;
  fitEstimate: FitEstimate | null;
  fitError: string | null;
  sessionActionPending: boolean;
  sessionError: string | null;
  onStopSession: (sessionId: string) => Promise<void>;
  onStartSession: (engineId: string, modelFile: string) => Promise<void>;
  isGenerating: boolean;
}

export function ChatConfigPanel({
  engines,
  installedEngines,
  sessions,
  downloads,
  loadedDownloadsCount,
  downloadsTotal,
  sessionDownloads,
  selectedEngineName,
  onSelectEngine,
  selectedEngine,
  isServerEngine,
  isSelfServedEngine,
  selectedModelFile,
  onSelectModelFile,
  modelName,
  onModelNameChange,
  modelNameError,
  fitStatus,
  fitEstimate,
  fitError,
  sessionActionPending,
  sessionError,
  onStopSession,
  onStartSession,
  isGenerating,
}: ChatConfigPanelProps) {
  const [sessionEngineId, setSessionEngineId] = useState<string>('');
  const effectiveSessionEngineId =
    sessionEngineId && installedEngines.some((item) => item.id === sessionEngineId)
      ? sessionEngineId
      : (installedEngines[0]?.id ?? '');
  const sessionEngine = installedEngines.find((item) => item.id === effectiveSessionEngineId);
  const sessionModels = sessionEngine
    ? sessionDownloads
        .filter(
          (download) =>
            download.kind === 'file' && installedEngineTakesFile(sessionEngine, download.fileName),
        )
        .map(buildModelFilePath)
    : [];
  const [sessionModelFile, setSessionModelFile] = useState<string>('');
  const effectiveSessionModelFile = sessionModels.includes(sessionModelFile)
    ? sessionModelFile
    : (sessionModels[0] ?? '');

  const takesFolder = selectedEngine ? engineTakesFolder(selectedEngine) : false;
  const emptyTitle =
    loadedDownloadsCount === 0
      ? 'Nessun modello scaricato'
      : takesFolder
        ? 'Nessuna cartella modello scaricata'
        : 'Nessun file modello scaricato';
  const emptyHint =
    loadedDownloadsCount === 0
      ? 'Scarica un file pesi verificato per eseguirlo con questo motore locale.'
      : takesFolder
        ? 'Questo motore carica la cartella completa di un modello (safetensors, AWQ, GPTQ o FP8): scaricala dal Setup.'
        : 'Questo motore carica un singolo file pesi (per esempio GGUF): scaricalo dal Setup.';

  const verdictMeta = fitEstimate ? describeFitVerdict(fitEstimate.verdict) : null;

  return (
    <div className="space-y-4">
      <section
        aria-labelledby="chat-config-heading"
        className="rounded-2xl border border-borderSubtle bg-surface p-5"
      >
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Cpu className="h-4 w-4 text-primaryBright" aria-hidden="true" />
            <h2
              id="chat-config-heading"
              className="text-balance text-sm font-semibold text-[#F8FAFC]"
            >
              Motore e modello
            </h2>
          </div>
          {selectedEngine ? (
            <Badge variant={selectedEngine.installed ? 'success' : 'warning'}>
              {selectedEngine.installed ? 'Installato' : 'Non installato'}
            </Badge>
          ) : null}
        </div>

        <div className="mt-4 space-y-4">
          <div>
            <label
              htmlFor="chat-engine"
              className="block text-xs font-medium text-[#94A3B8]"
            >
              Motore di inferenza
            </label>
            <select
              id="chat-engine"
              name="engine"
              disabled={isGenerating}
              value={selectedEngineName}
              onChange={(event) => onSelectEngine(event.target.value)}
              className="mt-1.5 w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 text-sm text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright disabled:opacity-60"
            >
              {engines.map((engine) => (
                <option key={engine.name} value={engine.name}>
                  {engine.name} ({engine.version}){engine.installed ? '' : ' [non installato]'}
                </option>
              ))}
            </select>
            {selectedEngine && !selectedEngine.installed ? (
              <p className="mt-1.5 text-xs text-statusWarning">
                Questo motore è solo dichiarato e non risulta installato su questa macchina.{' '}
                <Link
                  to="/machines"
                  className="underline hover:text-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
                >
                  Verifica su Macchine
                </Link>
              </p>
            ) : null}
          </div>

          {isSelfServedEngine ? (
            <div className="rounded-xl border border-borderSubtle bg-elevated p-3.5 text-xs text-[#94A3B8]">
              Il motore <span translate="no" className="font-mono text-[#F8FAFC]">managed</span> usa
              automaticamente il modello servito dalla sessione attiva.
            </div>
          ) : isServerEngine ? (
            <div>
              <label
                htmlFor="chat-model-name"
                className="block text-xs font-medium text-[#94A3B8]"
              >
                Nome modello servito
              </label>
              <input
                id="chat-model-name"
                name="modelName"
                type="text"
                autoComplete="off"
                spellCheck={false}
                disabled={isGenerating}
                value={modelName}
                onChange={(event) => onModelNameChange(event.target.value)}
                placeholder="es. llama3.2:latest…"
                aria-invalid={modelNameError ? true : undefined}
                aria-describedby={modelNameError ? 'chat-model-name-error' : undefined}
                className="mt-1.5 w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 font-mono text-sm text-[#F8FAFC] placeholder:text-[#64748B] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright disabled:opacity-60"
              />
              {modelNameError ? (
                <p id="chat-model-name-error" className="mt-1 text-xs text-statusDanger">
                  {modelNameError}
                </p>
              ) : (
                <p className="mt-1 text-xs text-[#64748B]">
                  Inserisci l&apos;identificativo servito dal server OpenAI-compatibile locale.
                </p>
              )}
            </div>
          ) : downloads.length === 0 ? (
            <div className="rounded-xl border border-statusWarning/30 bg-statusWarning/10 p-4 text-sm text-[#F8FAFC]">
              <div className="flex items-start gap-2.5">
                <FolderDown
                  className="mt-0.5 h-4 w-4 shrink-0 text-statusWarning"
                  aria-hidden="true"
                />
                <div className="space-y-2">
                  <p className="font-medium">{emptyTitle}</p>
                  <p className="text-xs text-[#94A3B8]">{emptyHint}</p>
                  <Link
                    to="/setup"
                    className="inline-flex items-center rounded-lg bg-primary px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-primaryBright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
                  >
                    Vai al Setup
                  </Link>
                </div>
              </div>
            </div>
          ) : (
            <div>
              <label
                htmlFor="chat-model-file"
                className="block text-xs font-medium text-[#94A3B8]"
              >
                Modello scaricato
              </label>
              <select
                id="chat-model-file"
                name="modelFile"
                disabled={isGenerating}
                value={selectedModelFile}
                onChange={(event) => onSelectModelFile(event.target.value)}
                className="mt-1.5 w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 text-sm text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright disabled:opacity-60"
              >
                {downloads.map((download) => {
                  const path = buildModelFilePath(download);
                  return (
                    <option key={download.id} value={path}>
                      {path} ({download.kind === 'folder' ? 'cartella, ' : ''}
                      {formatBytes(download.sizeBytes)})
                    </option>
                  );
                })}
              </select>
              {downloadsTotal > loadedDownloadsCount ? (
                <p className="mt-1 text-xs text-[#94A3B8]">
                  Mostrati {loadedDownloadsCount} di {downloadsTotal} modelli scaricati.{' '}
                  <Link
                    to="/machines"
                    className="text-primaryBright underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
                  >
                    Vedi la lista completa
                  </Link>
                </p>
              ) : null}
            </div>
          )}

          {!isServerEngine && downloads.length > 0 ? (
            <div className="rounded-xl border border-borderSubtle bg-elevated p-3.5">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-medium text-[#94A3B8]">
                  Stima pre-esecuzione
                </span>
                {verdictMeta ? (
                  <Badge variant={verdictMeta.variant}>{verdictMeta.label}</Badge>
                ) : null}
              </div>

              {fitStatus === 'loading' ? (
                <p className="mt-2 text-xs text-[#94A3B8]">Calcolo stima in corso…</p>
              ) : fitStatus === 'unknown' ? (
                <p className="mt-2 text-xs text-[#94A3B8]">
                  Stima non disponibile: il repository non ha config.json.
                </p>
              ) : fitEstimate ? (
                <dl className="mt-2.5 grid grid-cols-2 gap-2 text-xs">
                  <div>
                    <dt className="text-[#64748B]">Velocità stimata</dt>
                    <dd className="mt-0.5 font-mono font-medium tabular-nums text-[#F8FAFC]">
                      {formatTokensPerSecond(fitEstimate.tokensPerSecond)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#64748B]">Layer su GPU</dt>
                    <dd className="mt-0.5 font-mono font-medium tabular-nums text-[#F8FAFC]">
                      {fitEstimate.gpuLayers} / {fitEstimate.totalLayers}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#64748B]">Memoria richiesta</dt>
                    <dd className="mt-0.5 font-mono font-medium tabular-nums text-[#F8FAFC]">
                      {formatBytes(fitEstimate.requiredBytes)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#64748B]">Contesto</dt>
                    <dd className="mt-0.5 font-mono font-medium tabular-nums text-[#F8FAFC]">
                      {fitEstimate.context} token
                    </dd>
                  </div>
                </dl>
              ) : (
                <p className="mt-2 text-xs text-[#64748B]">
                  {fitError ?? 'Stima non disponibile per questo modello.'}
                </p>
              )}
            </div>
          ) : null}
        </div>
      </section>

      <section
        aria-labelledby="chat-sessions-heading"
        className="rounded-2xl border border-borderSubtle bg-surface p-5"
      >
        <div className="flex items-center gap-2">
          <Server className="h-4 w-4 text-primaryBright" aria-hidden="true" />
          <h2
            id="chat-sessions-heading"
            className="text-balance text-sm font-semibold text-[#F8FAFC]"
          >
            Sessioni motore attive
          </h2>
        </div>

        {sessionError ? (
          <p role="alert" className="mt-2 text-xs text-statusDanger">
            {sessionError}
          </p>
        ) : null}

        {sessions.length > 0 ? (
          <ul className="mt-3 space-y-2">
            {sessions.map((session) => (
              <li
                key={session.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-borderSubtle bg-elevated p-3"
              >
                <div className="min-w-0">
                  <p translate="no" className="truncate text-xs font-semibold text-[#F8FAFC]">
                    {session.engineId}
                  </p>
                  <p translate="no" className="truncate font-mono text-xs text-[#94A3B8]">
                    {session.baseUrl}
                  </p>
                </div>
                <button
                  type="button"
                  disabled={sessionActionPending}
                  onClick={() => void onStopSession(session.id)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-borderSubtle bg-surface px-2.5 py-1.5 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright disabled:opacity-50"
                >
                  <Square className="h-3 w-3" aria-hidden="true" />
                  <span>Ferma sessione</span>
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <div className="mt-3 space-y-3">
            <p className="text-xs text-[#94A3B8]">
              Nessuna sessione gestita avviata al momento.
            </p>
            {installedEngines.length > 0 ? (
              <div className="flex flex-wrap items-end gap-2">
                <div className="min-w-0 flex-1">
                  <label
                    htmlFor="chat-session-engine"
                    className="block text-xs font-medium text-[#94A3B8]"
                  >
                    Motore installato
                  </label>
                  <select
                    id="chat-session-engine"
                    name="sessionEngine"
                    disabled={sessionActionPending}
                    value={effectiveSessionEngineId}
                    onChange={(event) => setSessionEngineId(event.target.value)}
                    className="mt-1 w-full rounded-lg border border-borderSubtle bg-elevated px-2.5 py-1.5 text-xs text-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
                  >
                    {installedEngines.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.name} ({item.version})
                      </option>
                    ))}
                  </select>
                </div>
                {sessionModels.length > 0 ? (
                  <div className="min-w-0 flex-1">
                    <label
                      htmlFor="chat-session-model"
                      className="block text-xs font-medium text-[#94A3B8]"
                    >
                      Modello della sessione
                    </label>
                    <select
                      id="chat-session-model"
                      name="sessionModel"
                      disabled={sessionActionPending}
                      value={effectiveSessionModelFile}
                      onChange={(event) => setSessionModelFile(event.target.value)}
                      className="mt-1 w-full rounded-lg border border-borderSubtle bg-elevated px-2.5 py-1.5 font-mono text-xs text-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
                    >
                      {sessionModels.map((path) => (
                        <option key={path} value={path}>
                          {path}
                        </option>
                      ))}
                    </select>
                  </div>
                ) : (
                  <p className="w-full text-xs text-statusWarning">
                    Nessun file scaricato adatto a questo motore
                    {sessionEngine ? ` (formati: ${sessionEngine.supportedFormats.join(', ')})` : ''}.
                  </p>
                )}
                <button
                  type="button"
                  disabled={
                    sessionActionPending || !effectiveSessionEngineId || !effectiveSessionModelFile
                  }
                  onClick={() =>
                    void onStartSession(effectiveSessionEngineId, effectiveSessionModelFile)
                  }
                  className="inline-flex items-center gap-1.5 rounded-lg border border-borderSubtle bg-elevated px-3 py-1.5 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright disabled:opacity-50"
                >
                  <Play className="h-3 w-3" aria-hidden="true" />
                  <span>{sessionActionPending ? 'Avvio…' : 'Avvia sessione'}</span>
                </button>
              </div>
            ) : null}
          </div>
        )}
      </section>
    </div>
  );
}
