import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { listAllModelDownloads } from '@/features/downloads/api';
import { buildModelFilePath, type ModelDownloadRead } from '@/features/downloads/schemas';
import { listEngines, listInstalledEngines } from '@/features/engines/api';
import {
  engineTakesFile,
  engineTakesFolder,
  isSelfServedEngine,
  isServerDefinedEngine,
} from '@/features/engines/format';
import type { InstalledEngine, RegisteredEngine } from '@/features/engines/schemas';
import {
  jobDoneEventSchema,
  jobErrorEventSchema,
  openJobStream,
  parseJobEventPayload,
} from '@/features/jobs/api';
import { getModelRequirements } from '@/features/setup/api';
import type { RequirementsFitStatus } from '@/features/setup/schemas';
import { ApiError } from '@/lib/http';
import { useT } from '@/lib/i18n';
import {
  getFitEstimate,
  listEngineSessions,
  startEngineSession,
  stopEngineSession,
} from '../api';
import { mapChatErrorMessage } from '../format';
import type { EngineSession, FitEstimate } from '../schemas';

export type SetupLoadStatus = 'loading' | 'ready' | 'error';
export type FitLoadStatus = 'idle' | 'loading' | 'ready' | 'unknown' | 'error';

export interface UseChatSetupResult {
  loadStatus: SetupLoadStatus;
  loadError: string | null;
  engines: RegisteredEngine[];
  installedEngines: InstalledEngine[];
  sessions: EngineSession[];
  downloads: ModelDownloadRead[];
  downloadsTotal: number;
  engineDownloads: ModelDownloadRead[];
  selectedEngineName: string;
  setSelectedEngineName: (name: string) => void;
  selectedEngine: RegisteredEngine | null;
  isServerEngine: boolean;
  isSelfServedEngine: boolean;
  selectedModelFile: string;
  setSelectedModelFile: (modelFile: string) => void;
  selectedDownload: ModelDownloadRead | null;
  modelName: string;
  setModelName: (name: string) => void;
  fitContext: number;
  setFitContext: (context: number) => void;
  fitStatus: FitLoadStatus;
  fitEstimate: FitEstimate | null;
  fitError: string | null;
  sessionActionPending: boolean;
  sessionError: string | null;
  reload: () => Promise<void>;
  stopSession: (sessionId: string) => Promise<void>;
  startSession: (engineId: string, modelFile: string) => Promise<void>;
}

function extractEventData(event: Event): string | null {
  if ('data' in event) {
    const candidate: unknown = Reflect.get(event, 'data');
    return typeof candidate === 'string' ? candidate : null;
  }
  return null;
}

export function useChatSetup(): UseChatSetupResult {
  const navigate = useNavigate();
  const t = useT();

  const [loadStatus, setLoadStatus] = useState<SetupLoadStatus>('loading');
  const [loadErrorVal, setLoadErrorVal] = useState<unknown>(null);
  const [hasLoadError, setHasLoadError] = useState(false);
  const [engines, setEngines] = useState<RegisteredEngine[]>([]);
  const [installedEngines, setInstalledEngines] = useState<InstalledEngine[]>([]);
  const [sessions, setSessions] = useState<EngineSession[]>([]);
  const [downloads, setDownloads] = useState<ModelDownloadRead[]>([]);
  const [downloadsTotal, setDownloadsTotal] = useState<number>(0);

  const [selectedEngineName, setSelectedEngineName] = useState<string>('');
  const [selectedModelFile, setSelectedModelFile] = useState<string>('');
  const [modelName, setModelName] = useState<string>('');
  const [fitContext, setFitContext] = useState<number>(4096);

  const [fitStatus, setFitStatus] = useState<FitLoadStatus>('idle');
  const [fitEstimate, setFitEstimate] = useState<FitEstimate | null>(null);
  const [fitErrorVal, setFitErrorVal] = useState<unknown>(null);
  const [hasFitError, setHasFitError] = useState(false);

  const [sessionActionPending, setSessionActionPending] = useState<boolean>(false);
  const [sessionErrorSource, setSessionErrorSource] = useState<
    { kind: 'none' } | { kind: 'stop'; error: unknown } | { kind: 'start'; error: unknown }
  >({ kind: 'none' });

  const loadRequestIdRef = useRef(0);
  const fitRequestIdRef = useRef(0);
  const fitStatusCacheRef = useRef<Map<string, RequirementsFitStatus>>(new Map());
  const sessionSourceRef = useRef<EventSource | null>(null);

  const closeSessionStream = useCallback(() => {
    if (sessionSourceRef.current) {
      sessionSourceRef.current.close();
      sessionSourceRef.current = null;
    }
  }, []);

  useEffect(() => {
    return () => {
      closeSessionStream();
    };
  }, [closeSessionStream]);

  const reload = useCallback(async () => {
    const requestId = ++loadRequestIdRef.current;
    fitStatusCacheRef.current.clear();
    setLoadStatus('loading');
    setHasLoadError(false);
    setLoadErrorVal(null);

    try {
      const [enginesRes, installedRes, sessionsRes, downloadsRes] = await Promise.all([
        listEngines(),
        listInstalledEngines(),
        listEngineSessions(),
        listAllModelDownloads(),
      ]);

      if (loadRequestIdRef.current !== requestId) {
        return;
      }

      setEngines(enginesRes.items);
      setInstalledEngines(installedRes.items);
      setSessions(sessionsRes.items);
      setDownloads(downloadsRes.items);
      setDownloadsTotal(downloadsRes.total);

      setSelectedEngineName((prev) => {
        if (prev && enginesRes.items.some((engine) => engine.name === prev)) {
          return prev;
        }
        const firstInstalled = enginesRes.items.find((engine) => engine.installed);
        return firstInstalled?.name ?? enginesRes.items[0]?.name ?? '';
      });

      setLoadStatus('ready');
    } catch (error) {
      if (loadRequestIdRef.current !== requestId) {
        return;
      }
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setLoadStatus('error');
      setLoadErrorVal(error);
      setHasLoadError(true);
    }
  }, [navigate]);

  useEffect(() => {
    void reload();
  }, [reload]);

  const selectedEngine = useMemo(
    () => engines.find((engine) => engine.name === selectedEngineName) ?? null,
    [engines, selectedEngineName],
  );

  const isServerEngine = useMemo(
    () => isServerDefinedEngine(selectedEngine),
    [selectedEngine],
  );

  const isSelfServed = useMemo(
    () => isSelfServedEngine(selectedEngine),
    [selectedEngine],
  );

  // A server engine takes a served name, never a download (it gets an empty list).
  const engineDownloads = useMemo(() => {
    if (!selectedEngine) {
      return downloads;
    }
    return downloads.filter((download) =>
      download.kind === 'folder'
        ? engineTakesFolder(selectedEngine)
        : engineTakesFile(selectedEngine),
    );
  }, [downloads, selectedEngine]);

  useEffect(() => {
    setSelectedModelFile((prev) => {
      if (engineDownloads.some((download) => buildModelFilePath(download) === prev)) {
        return prev;
      }
      return engineDownloads[0] ? buildModelFilePath(engineDownloads[0]) : '';
    });
  }, [engineDownloads]);

  const selectedDownload = useMemo(
    () =>
      engineDownloads.find((download) => buildModelFilePath(download) === selectedModelFile) ??
      null,
    [engineDownloads, selectedModelFile],
  );

  useEffect(() => {
    if (loadStatus !== 'ready' || isServerEngine || !selectedDownload) {
      setFitStatus('idle');
      setFitEstimate(null);
      setHasFitError(false);
      setFitErrorVal(null);
      return;
    }

    const requestId = ++fitRequestIdRef.current;
    setFitStatus('loading');
    setFitEstimate(null);
    setHasFitError(false);
    setFitErrorVal(null);

    void (async () => {
      try {
        // P1.27 N1: check requirements fitStatus first so GGUF repos without config.json
        // do not trigger a 422 on GET /api/lab/fit; cache by modelId across context edits.
        let modelFitStatus = fitStatusCacheRef.current.get(selectedDownload.modelId);
        if (!modelFitStatus) {
          const requirements = await getModelRequirements(selectedDownload.modelId);
          if (fitRequestIdRef.current !== requestId) {
            return;
          }
          modelFitStatus = requirements.fitStatus;
          fitStatusCacheRef.current.set(selectedDownload.modelId, modelFitStatus);
        }

        if (modelFitStatus === 'unknown') {
          setFitEstimate(null);
          setFitStatus('unknown');
          setHasFitError(false);
          setFitErrorVal(null);
          return;
        }

        const estimate = await getFitEstimate({
          modelId: selectedDownload.modelId,
          weightFile: selectedDownload.fileName,
          context: fitContext,
        });
        if (fitRequestIdRef.current !== requestId) {
          return;
        }
        setFitEstimate(estimate);
        setFitStatus('ready');
      } catch (error: unknown) {
        if (fitRequestIdRef.current !== requestId) {
          return;
        }
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true });
          return;
        }
        setFitEstimate(null);
        setFitStatus('error');
        setFitErrorVal(error);
        setHasFitError(true);
      }
    })();
  }, [loadStatus, isServerEngine, selectedDownload, fitContext, navigate]);

  const refreshSessions = useCallback(async () => {
    const res = await listEngineSessions();
    setSessions(res.items);
  }, []);

  const stopSession = useCallback(
    async (sessionId: string) => {
      setSessionActionPending(true);
      setSessionErrorSource({ kind: 'none' });
      try {
        await stopEngineSession(sessionId);
        await refreshSessions();
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true });
          return;
        }
        setSessionErrorSource({ kind: 'stop', error });
      } finally {
        setSessionActionPending(false);
      }
    },
    [navigate, refreshSessions],
  );

  const startSession = useCallback(
    async (engineId: string, modelFile: string) => {
      closeSessionStream();
      setSessionActionPending(true);
      setSessionErrorSource({ kind: 'none' });
      try {
        const job = await startEngineSession({ engineId, modelFile });
        await new Promise<void>((resolve, reject) => {
          const source = openJobStream(job.id);
          sessionSourceRef.current = source;

          const finish = () => {
            source.close();
            if (sessionSourceRef.current === source) {
              sessionSourceRef.current = null;
            }
          };

          source.addEventListener('done', (event) => {
            const raw = extractEventData(event);
            const parsed = raw ? parseJobEventPayload(raw, jobDoneEventSchema) : null;
            finish();
            if (!parsed) {
              reject(new Error('invalid_done_event'));
              return;
            }
            resolve();
          });

          source.addEventListener('error', (event) => {
            const raw = extractEventData(event);
            const parsed = raw ? parseJobEventPayload(raw, jobErrorEventSchema) : null;
            finish();
            reject(
              new ApiError({
                status: 500,
                code: parsed?.code ?? 'engine_start_failed',
                message: parsed?.message ?? 'engine_start_failed',
              }),
            );
          });
        });
        await refreshSessions();
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true });
          return;
        }
        setSessionErrorSource({ kind: 'start', error });
      } finally {
        setSessionActionPending(false);
      }
    },
    [closeSessionStream, navigate, refreshSessions],
  );

  const loadError = hasLoadError
    ? mapChatErrorMessage(loadErrorVal, t.chat.loadSetupFallback, t)
    : null;
  const fitError = hasFitError
    ? mapChatErrorMessage(fitErrorVal, t.chat.fitUnavailableFallback, t)
    : null;
  const sessionError =
    sessionErrorSource.kind === 'stop'
      ? mapChatErrorMessage(sessionErrorSource.error, t.chat.stopSessionError, t)
      : sessionErrorSource.kind === 'start'
        ? mapChatErrorMessage(sessionErrorSource.error, t.chat.startSessionError, t)
        : null;

  return {
    loadStatus,
    loadError,
    engines,
    installedEngines,
    sessions,
    downloads,
    downloadsTotal,
    engineDownloads,
    selectedEngineName,
    setSelectedEngineName,
    selectedEngine,
    isServerEngine,
    isSelfServedEngine: isSelfServed,
    selectedModelFile,
    setSelectedModelFile,
    selectedDownload,
    modelName,
    setModelName,
    fitContext,
    setFitContext,
    fitStatus,
    fitEstimate,
    fitError,
    sessionActionPending,
    sessionError,
    reload,
    stopSession,
    startSession,
  };
}
