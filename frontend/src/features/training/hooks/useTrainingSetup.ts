import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { listAllModelDownloads } from '@/features/downloads/api';
import type { ModelDownloadRead } from '@/features/downloads/schemas';
import { listMachines, listMachineTargets } from '@/features/machines/api';
import { useColabOAuth } from '@/features/machines/hooks/useColabOAuth';
import type { Machine, MachineTarget } from '@/features/machines/schemas';
import { listArtifacts } from '@/features/quantization/api';
import type { Artifact } from '@/features/quantization/schemas';
import { ApiError } from '@/lib/http';
import { getTrainingGate } from '../api';
import { COLAB_MACHINE_ID } from '../constants';
import { mapTrainingErrorMessage, useTrainingT } from '../i18n';
import type { TrainingGate } from '../schemas';

export type SetupLoadStatus = 'loading' | 'ready' | 'error';
export type GateLoadStatus = 'loading' | 'ready' | 'error';

export interface TrainingErrorState {
  code: string | null;
  message: string;
  serverMessage: string | null;
}

export interface UseTrainingSetupResult {
  loadStatus: SetupLoadStatus;
  loadError: TrainingErrorState | null;
  folderDownloads: ModelDownloadRead[];
  machines: Machine[];
  machinesAvailable: boolean;
  targets: MachineTarget[];
  colabConnected: boolean;
  markColabNotConnected: () => void;
  selectedMachineId: string;
  setSelectedMachineId: (machineId: string) => void;
  gateStatus: GateLoadStatus;
  gateError: TrainingErrorState | null;
  qloraGate: TrainingGate | null;
  lora16Gate: TrainingGate | null;
  artifactsById: Record<string, Artifact>;
  reloadSetup: () => Promise<void>;
  reloadGate: () => Promise<void>;
  refreshArtifacts: () => Promise<void>;
}

interface RawErrorSource {
  hasError: boolean;
  error: unknown;
  forbidden: boolean;
}

const EMPTY_RAW_ERROR: RawErrorSource = { hasError: false, error: null, forbidden: false };

function toRawError(error: unknown): RawErrorSource {
  return {
    hasError: true,
    error,
    forbidden: error instanceof ApiError && error.status === 403 && error.code !== 'csrf_invalid',
  };
}

function resolveError(
  raw: RawErrorSource,
  t: ReturnType<typeof useTrainingT>['t'],
  tt: ReturnType<typeof useTrainingT>['tt'],
  fallback: string,
): TrainingErrorState | null {
  if (!raw.hasError) {
    return null;
  }
  if (raw.forbidden) {
    return { code: 'forbidden', message: t.errors.forbidden, serverMessage: null };
  }
  const err = raw.error;
  if (err instanceof ApiError) {
    return {
      code: err.code,
      message: mapTrainingErrorMessage(err, t, tt, fallback),
      serverMessage: err.code === 'http_error' ? null : err.message,
    };
  }
  return { code: null, message: fallback, serverMessage: null };
}

function deduplicateFolderDownloads(items: ModelDownloadRead[]): ModelDownloadRead[] {
  const seen = new Set<string>();
  const folders: ModelDownloadRead[] = [];
  for (const item of items) {
    if (item.kind !== 'folder' || item.status !== 'succeeded') {
      continue;
    }
    if (seen.has(item.modelId)) {
      continue;
    }
    seen.add(item.modelId);
    folders.push(item);
  }
  return folders;
}

export function useTrainingSetup(): UseTrainingSetupResult {
  const navigate = useNavigate();
  const location = useLocation();
  const { t, tt } = useTrainingT();
  const colabOAuth = useColabOAuth();

  const [loadStatus, setLoadStatus] = useState<SetupLoadStatus>('loading');
  const [rawLoadError, setRawLoadError] = useState<RawErrorSource>(EMPTY_RAW_ERROR);
  const [folderDownloads, setFolderDownloads] = useState<ModelDownloadRead[]>([]);
  const [machines, setMachines] = useState<Machine[]>([]);
  const [machinesAvailable, setMachinesAvailable] = useState(false);
  const [targets, setTargets] = useState<MachineTarget[]>([]);
  const [selectedMachineId, setSelectedMachineId] = useState('');
  const [artifactsById, setArtifactsById] = useState<Record<string, Artifact>>({});

  const [gateStatus, setGateStatus] = useState<GateLoadStatus>('loading');
  const [rawGateError, setRawGateError] = useState<RawErrorSource>(EMPTY_RAW_ERROR);
  const [qloraGate, setQloraGate] = useState<TrainingGate | null>(null);
  const [lora16Gate, setLora16Gate] = useState<TrainingGate | null>(null);

  const setupReqRef = useRef(0);
  const gateReqRef = useRef(0);

  const refreshArtifacts = useCallback(async () => {
    try {
      const res = await listArtifacts(50, 0);
      const next: Record<string, Artifact> = {};
      for (const item of res.items) {
        next[item.id] = item;
      }
      setArtifactsById(next);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true, state: { from: location } });
      }
    }
  }, [navigate, location]);

  const reloadSetup = useCallback(async () => {
    const requestId = ++setupReqRef.current;
    setLoadStatus('loading');
    setRawLoadError(EMPTY_RAW_ERROR);

    try {
      const machinesPromise = listMachines().catch((err: unknown) => {
        if (err instanceof ApiError && err.status === 401) {
          throw err;
        }
        return null;
      });
      const artifactsPromise = listArtifacts(50, 0).catch((err: unknown) => {
        if (err instanceof ApiError && err.status === 401) {
          throw err;
        }
        return null;
      });

      const targetsPromise = listMachineTargets('lora').catch((err: unknown) => {
        if (err instanceof ApiError && err.status === 401) {
          throw err;
        }
        return null;
      });

      const [downloadsRes, machinesRes, artifactsRes, targetsRes] = await Promise.all([
        listAllModelDownloads(),
        machinesPromise,
        artifactsPromise,
        targetsPromise,
      ]);

      if (setupReqRef.current !== requestId) {
        return;
      }

      setFolderDownloads(deduplicateFolderDownloads(downloadsRes.items));

      if (targetsRes) {
        setTargets(targetsRes.items);
      } else {
        setTargets([]);
      }

      if (machinesRes && machinesRes.items.length > 0) {
        setMachines(machinesRes.items);
        setMachinesAvailable(true);
        setSelectedMachineId((prev) => {
          if (
            prev &&
            (prev === COLAB_MACHINE_ID || machinesRes.items.some((m) => m.id === prev))
          ) {
            return prev;
          }
          const local = machinesRes.items.find((m) => m.isLocal);
          return local?.id ?? machinesRes.items[0]?.id ?? '';
        });
      } else {
        setMachines([]);
        setMachinesAvailable(false);
        setSelectedMachineId((prev) => (prev === COLAB_MACHINE_ID ? prev : ''));
      }

      if (artifactsRes) {
        const next: Record<string, Artifact> = {};
        for (const item of artifactsRes.items) {
          next[item.id] = item;
        }
        setArtifactsById(next);
      }

      setLoadStatus('ready');
    } catch (error) {
      if (setupReqRef.current !== requestId) {
        return;
      }
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true, state: { from: location } });
        return;
      }
      setLoadStatus('error');
      setRawLoadError(toRawError(error));
    }
  }, [navigate, location]);

  useEffect(() => {
    void reloadSetup();
  }, [reloadSetup]);

  const colabConnected = colabOAuth.status === 'connected';

  useEffect(() => {
    if (colabOAuth.status === 'loading' || colabConnected) {
      return;
    }
    if (selectedMachineId === COLAB_MACHINE_ID) {
      const local = machines.find((m) => m.isLocal);
      setSelectedMachineId(local?.id ?? machines[0]?.id ?? '');
    }
  }, [colabOAuth.status, colabConnected, selectedMachineId, machines]);

  const reloadGate = useCallback(async () => {
    if (loadStatus !== 'ready') {
      return;
    }
    if (selectedMachineId === COLAB_MACHINE_ID) {
      gateReqRef.current += 1;
      setQloraGate(null);
      setLora16Gate(null);
      setRawGateError(EMPTY_RAW_ERROR);
      setGateStatus('ready');
      return;
    }
    const requestId = ++gateReqRef.current;
    setGateStatus('loading');
    setRawGateError(EMPTY_RAW_ERROR);

    const machineArg = selectedMachineId.trim().length > 0 ? selectedMachineId : undefined;

    try {
      const [qlora, lora16] = await Promise.all([
        getTrainingGate('qlora', machineArg),
        getTrainingGate('lora16', machineArg),
      ]);
      if (gateReqRef.current !== requestId) {
        return;
      }
      setQloraGate(qlora);
      setLora16Gate(lora16);
      setGateStatus('ready');
    } catch (error) {
      if (gateReqRef.current !== requestId) {
        return;
      }
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true, state: { from: location } });
        return;
      }
      setQloraGate(null);
      setLora16Gate(null);
      setGateStatus('error');
      setRawGateError(toRawError(error));
    }
  }, [loadStatus, selectedMachineId, navigate, location]);

  useEffect(() => {
    if (loadStatus !== 'ready') {
      return;
    }
    void reloadGate();
  }, [loadStatus, selectedMachineId, reloadGate]);

  const loadError = useMemo(
    () => resolveError(rawLoadError, t, tt, tt.page.loadSetupError),
    [rawLoadError, t, tt],
  );

  const gateError = useMemo(
    () => resolveError(rawGateError, t, tt, tt.gate.errorFallback),
    [rawGateError, t, tt],
  );

  return {
    loadStatus,
    loadError,
    folderDownloads,
    machines,
    machinesAvailable,
    targets,
    colabConnected,
    markColabNotConnected: colabOAuth.markNotConnected,
    selectedMachineId,
    setSelectedMachineId,
    gateStatus,
    gateError,
    qloraGate,
    lora16Gate,
    artifactsById,
    reloadSetup,
    reloadGate,
    refreshArtifacts,
  };
}
