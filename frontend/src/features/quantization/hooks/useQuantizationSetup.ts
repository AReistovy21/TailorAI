import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { listAllModelDownloads } from '@/features/downloads/api';
import type { ModelDownloadRead } from '@/features/downloads/schemas';
import { listEngines } from '@/features/engines/api';
import type { RegisteredEngine } from '@/features/engines/schemas';
import { listMachines, listMachineTargets } from '@/features/machines/api';
import type { Machine, MachineTarget } from '@/features/machines/schemas';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { listQuantizationOptions } from '../api';
import { GPU_ARCH_PATTERN, type QuantizationOption } from '../schemas';

export type SetupLoadStatus = 'loading' | 'ready' | 'error';
export type OptionsLoadStatus = 'idle' | 'loading' | 'ready' | 'error';

export interface QuantizationErrorState {
  code: string | null;
  message: string;
}

export interface UseQuantizationSetupResult {
  loadStatus: SetupLoadStatus;
  loadError: string | null;
  folderDownloads: ModelDownloadRead[];
  machines: Machine[];
  targets: MachineTarget[];
  machinesAvailable: boolean;
  selectedMachineId: string;
  setSelectedMachineId: (machineId: string) => void;
  engines: RegisteredEngine[];
  selectedSourceModel: string;
  setSelectedSourceModel: (modelId: string) => void;
  selectedEngine: string;
  setSelectedEngine: (engine: string) => void;
  gpuArch: string;
  setGpuArch: (arch: string) => void;
  options: QuantizationOption[];
  optionsStatus: OptionsLoadStatus;
  optionsError: QuantizationErrorState | null;
  reloadSetup: () => Promise<void>;
  reloadOptions: () => Promise<void>;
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

function pickDefaultEngine(engines: RegisteredEngine[]): string {
  const llama = engines.find((engine) => engine.name === 'llama.cpp');
  if (llama) {
    return llama.name;
  }
  const installed = engines.find((engine) => engine.installed);
  return installed?.name ?? engines[0]?.name ?? '';
}

export function useQuantizationSetup(): UseQuantizationSetupResult {
  const navigate = useNavigate();
  const location = useLocation();
  const t = useT();

  const [loadStatus, setLoadStatus] = useState<SetupLoadStatus>('loading');
  const [loadErrorSource, setLoadErrorSource] = useState<{
    hasError: boolean;
    error: unknown;
    forbidden: boolean;
  }>({ hasError: false, error: null, forbidden: false });

  const [folderDownloads, setFolderDownloads] = useState<ModelDownloadRead[]>([]);
  const [machines, setMachines] = useState<Machine[]>([]);
  const [targets, setTargets] = useState<MachineTarget[]>([]);
  const [machinesAvailable, setMachinesAvailable] = useState(false);
  const [selectedMachineId, setSelectedMachineId] = useState('');
  const [engines, setEngines] = useState<RegisteredEngine[]>([]);
  const [selectedSourceModel, setSelectedSourceModel] = useState('');
  const [selectedEngine, setSelectedEngine] = useState('');
  const [gpuArch, setGpuArch] = useState('');

  const [options, setOptions] = useState<QuantizationOption[]>([]);
  const [optionsStatus, setOptionsStatus] = useState<OptionsLoadStatus>('idle');
  const [optionsErrorSource, setOptionsErrorSource] = useState<{
    hasError: boolean;
    error: unknown;
    forbidden: boolean;
  }>({ hasError: false, error: null, forbidden: false });

  const setupReqRef = useRef(0);
  const optionsReqRef = useRef(0);

  const reloadSetup = useCallback(async () => {
    const requestId = ++setupReqRef.current;
    setLoadStatus('loading');
    setLoadErrorSource({ hasError: false, error: null, forbidden: false });

    try {
      const machinesPromise = listMachines().catch((err: unknown) => {
        if (err instanceof ApiError && err.status === 401) {
          throw err;
        }
        return null;
      });

      const targetsPromise = listMachineTargets('quantization').catch((err: unknown) => {
        if (err instanceof ApiError && err.status === 401) {
          throw err;
        }
        return null;
      });

      const [downloadsRes, enginesRes, machinesRes, targetsRes] = await Promise.all([
        listAllModelDownloads(),
        listEngines(),
        machinesPromise,
        targetsPromise,
      ]);

      if (setupReqRef.current !== requestId) {
        return;
      }

      const folders = deduplicateFolderDownloads(downloadsRes.items);
      setFolderDownloads(folders);
      setEngines(enginesRes.items);

      const nextMachines = machinesRes?.items ?? [];
      const nextTargets = targetsRes?.items ?? [];
      setMachines(nextMachines);
      setTargets(nextTargets);

      if (nextTargets.length > 0) {
        setMachinesAvailable(true);
        setSelectedMachineId((prev) => {
          if (prev && nextTargets.some((target) => target.machineId === prev)) {
            return prev;
          }
          if (folders.length === 0) {
            const runnableColab = nextTargets.find(
              (target) => target.kind === 'colab' && target.canRun,
            );
            if (runnableColab) {
              return runnableColab.machineId;
            }
          }
          const runnableLocal = nextTargets.find(
            (target) => target.kind === 'local' && target.canRun,
          );
          if (runnableLocal) {
            return runnableLocal.machineId;
          }
          const firstRunnable = nextTargets.find((target) => target.canRun);
          return firstRunnable?.machineId ?? nextTargets[0]?.machineId ?? '';
        });
      } else if (nextMachines.length > 0) {
        setMachinesAvailable(true);
        setSelectedMachineId((prev) => {
          if (prev && nextMachines.some((machine) => machine.id === prev)) {
            return prev;
          }
          const localMachine = nextMachines.find((machine) => machine.isLocal);
          return localMachine?.id ?? nextMachines[0]?.id ?? '';
        });
      } else {
        setMachinesAvailable(false);
        setSelectedMachineId('');
      }

      setSelectedSourceModel((prev) => {
        if (prev && prev.trim().length > 0) {
          return prev;
        }
        return folders[0]?.modelId ?? '';
      });

      setSelectedEngine((prev) => {
        if (prev && enginesRes.items.some((engine) => engine.name === prev)) {
          return prev;
        }
        return pickDefaultEngine(enginesRes.items);
      });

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
      setLoadErrorSource({
        hasError: true,
        error,
        forbidden: error instanceof ApiError && error.status === 403,
      });
    }
  }, [navigate, location]);

  useEffect(() => {
    void reloadSetup();
  }, [reloadSetup]);

  const trimmedGpuArch = gpuArch.trim();
  const isGpuArchValidOrEmpty = trimmedGpuArch.length === 0 || GPU_ARCH_PATTERN.test(trimmedGpuArch);

  const reloadOptions = useCallback(async () => {
    if (loadStatus !== 'ready' || !selectedEngine || !isGpuArchValidOrEmpty) {
      return;
    }

    const requestId = ++optionsReqRef.current;
    setOptionsStatus('loading');
    setOptionsErrorSource({ hasError: false, error: null, forbidden: false });

    try {
      const response = await listQuantizationOptions({
        engine: selectedEngine,
        gpuArch: trimmedGpuArch.length > 0 ? trimmedGpuArch : undefined,
        machineId: selectedMachineId.length > 0 ? selectedMachineId : undefined,
      });

      if (optionsReqRef.current !== requestId) {
        return;
      }

      setOptions(response.items);
      setOptionsStatus('ready');
    } catch (error) {
      if (optionsReqRef.current !== requestId) {
        return;
      }
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true, state: { from: location } });
        return;
      }
      setOptions([]);
      setOptionsStatus('error');
      setOptionsErrorSource({
        hasError: true,
        error,
        forbidden: error instanceof ApiError && error.status === 403,
      });
    }
  }, [loadStatus, selectedEngine, selectedMachineId, trimmedGpuArch, isGpuArchValidOrEmpty, navigate, location]);

  useEffect(() => {
    if (loadStatus !== 'ready' || !selectedEngine) {
      setOptions([]);
      setOptionsStatus('idle');
      return;
    }
    if (!isGpuArchValidOrEmpty) {
      return;
    }
    void reloadOptions();
  }, [loadStatus, selectedEngine, selectedMachineId, isGpuArchValidOrEmpty, reloadOptions]);

  const loadError = useMemo(() => {
    if (!loadErrorSource.hasError) {
      return null;
    }
    if (loadErrorSource.forbidden) {
      return t.errors.forbidden;
    }
    return mapDomainErrorMessage(loadErrorSource.error, t, t.quantization.loadSetupError);
  }, [loadErrorSource, t]);

  const optionsError = useMemo<QuantizationErrorState | null>(() => {
    if (!optionsErrorSource.hasError) {
      return null;
    }
    if (optionsErrorSource.forbidden) {
      return { code: 'forbidden', message: t.errors.forbidden };
    }
    const err = optionsErrorSource.error;
    return {
      code: err instanceof ApiError ? err.code : null,
      message: mapDomainErrorMessage(err, t, t.quantization.optionsLoadError),
    };
  }, [optionsErrorSource, t]);

  return {
    loadStatus,
    loadError,
    folderDownloads,
    machines,
    targets,
    machinesAvailable,
    selectedMachineId,
    setSelectedMachineId,
    engines,
    selectedSourceModel,
    setSelectedSourceModel,
    selectedEngine,
    setSelectedEngine,
    gpuArch,
    setGpuArch,
    options,
    optionsStatus,
    optionsError,
    reloadSetup,
    reloadOptions,
  };
}
