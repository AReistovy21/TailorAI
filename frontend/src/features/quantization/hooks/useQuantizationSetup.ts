import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { listAllModelDownloads } from '@/features/downloads/api';
import type { ModelDownloadRead } from '@/features/downloads/schemas';
import { listEngines } from '@/features/engines/api';
import type { RegisteredEngine } from '@/features/engines/schemas';
import { listMachines } from '@/features/machines/api';
import { useColabOAuth } from '@/features/machines/hooks/useColabOAuth';
import type { Machine } from '@/features/machines/schemas';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { listQuantizationOptions } from '../api';
import {
  COLAB_MACHINE_ID,
  GPU_ARCH_PATTERN,
  mergeQuantizationOptions,
  type QuantizationOption,
} from '../schemas';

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
  machinesAvailable: boolean;
  colabConnected: boolean;
  markColabNotConnected: () => void;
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
  const colabOAuth = useColabOAuth();

  const [loadStatus, setLoadStatus] = useState<SetupLoadStatus>('loading');
  const [loadErrorSource, setLoadErrorSource] = useState<{
    hasError: boolean;
    error: unknown;
    forbidden: boolean;
  }>({ hasError: false, error: null, forbidden: false });

  const [folderDownloads, setFolderDownloads] = useState<ModelDownloadRead[]>([]);
  const [machines, setMachines] = useState<Machine[]>([]);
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

      const [downloadsRes, enginesRes, machinesRes] = await Promise.all([
        listAllModelDownloads(),
        listEngines(),
        machinesPromise,
      ]);

      if (setupReqRef.current !== requestId) {
        return;
      }

      const folders = deduplicateFolderDownloads(downloadsRes.items);
      setFolderDownloads(folders);
      setEngines(enginesRes.items);

      const nextMachines = machinesRes?.items ?? [];
      setMachines(nextMachines);

      if (nextMachines.length > 0) {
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
  const colabConnected = colabOAuth.status === 'connected';
  const colabStatusLoading = colabOAuth.status === 'loading';

  const reloadOptions = useCallback(async () => {
    if (
      loadStatus !== 'ready' ||
      !selectedEngine ||
      !isGpuArchValidOrEmpty ||
      colabStatusLoading
    ) {
      return;
    }

    const requestId = ++optionsReqRef.current;
    setOptionsStatus('loading');
    setOptionsErrorSource({ hasError: false, error: null, forbidden: false });

    try {
      const hardwareMachineId =
        selectedMachineId.length > 0 && selectedMachineId !== COLAB_MACHINE_ID
          ? selectedMachineId
          : undefined;
      const localPromise = listQuantizationOptions({
        engine: selectedEngine,
        gpuArch: trimmedGpuArch.length > 0 ? trimmedGpuArch : undefined,
        machineId: hardwareMachineId,
      });
      const colabPromise = colabConnected
        ? listQuantizationOptions({
            engine: selectedEngine,
            machineId: COLAB_MACHINE_ID,
          }).catch((err: unknown) => {
            if (err instanceof ApiError && err.status === 401) {
              throw err;
            }
            return null;
          })
        : Promise.resolve(null);

      const [localResponse, colabResponse] = await Promise.all([localPromise, colabPromise]);

      if (optionsReqRef.current !== requestId) {
        return;
      }

      const merged = colabResponse
        ? mergeQuantizationOptions(localResponse.items, colabResponse.items)
        : localResponse.items;
      setOptions(merged);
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
  }, [
    loadStatus,
    selectedEngine,
    selectedMachineId,
    trimmedGpuArch,
    isGpuArchValidOrEmpty,
    colabConnected,
    colabStatusLoading,
    navigate,
    location,
  ]);

  useEffect(() => {
    if (loadStatus !== 'ready' || !selectedEngine) {
      setOptions([]);
      setOptionsStatus('idle');
      return;
    }
    if (!isGpuArchValidOrEmpty) {
      return;
    }
    if (colabStatusLoading) {
      setOptionsStatus('loading');
      return;
    }
    void reloadOptions();
  }, [
    loadStatus,
    selectedEngine,
    selectedMachineId,
    isGpuArchValidOrEmpty,
    colabStatusLoading,
    reloadOptions,
  ]);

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
    machinesAvailable,
    colabConnected,
    markColabNotConnected: colabOAuth.markNotConnected,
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
