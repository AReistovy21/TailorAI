import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { listAllModelDownloads } from '@/features/downloads/api';
import type { ModelDownloadRead } from '@/features/downloads/schemas';
import { listEngines } from '@/features/engines/api';
import type { RegisteredEngine } from '@/features/engines/schemas';
import { listMachines } from '@/features/machines/api';
import type { Machine } from '@/features/machines/schemas';
import { ApiError } from '@/lib/http';
import { useLanguage } from '@/lib/i18n';
import { getVerificationCopy, mapVerificationErrorMessage } from '../i18n';

export type SetupLoadStatus = 'loading' | 'ready' | 'error';

export interface UseVerificationSetupResult {
  loadStatus: SetupLoadStatus;
  machinesReady: boolean;
  loadError: string | null;
  machines: Machine[];
  machinesAvailable: boolean;
  selectedMachineId: string;
  setSelectedMachineId: (machineId: string) => void;
  engines: RegisteredEngine[];
  downloads: ModelDownloadRead[];
  reload: () => Promise<void>;
}

export function useVerificationSetup(): UseVerificationSetupResult {
  const navigate = useNavigate();
  const location = useLocation();
  const { language } = useLanguage();

  const [loadStatus, setLoadStatus] = useState<SetupLoadStatus>('loading');
  const [machinesReady, setMachinesReady] = useState(false);
  const [rawError, setRawError] = useState<{ hasError: boolean; error: unknown }>({
    hasError: false,
    error: null,
  });

  const [machines, setMachines] = useState<Machine[]>([]);
  const [machinesAvailable, setMachinesAvailable] = useState(false);
  const [selectedMachineId, setSelectedMachineId] = useState('');
  const [engines, setEngines] = useState<RegisteredEngine[]>([]);
  const [downloads, setDownloads] = useState<ModelDownloadRead[]>([]);

  const reqIdRef = useRef(0);

  const reload = useCallback(async () => {
    const requestId = ++reqIdRef.current;
    setLoadStatus('loading');
    setRawError({ hasError: false, error: null });

    try {
      const machinesPromise = listMachines().catch((err: unknown) => {
        if (err instanceof ApiError && err.status === 401) {
          throw err;
        }
        return null;
      });

      const [machinesRes, enginesRes, downloadsRes] = await Promise.all([
        machinesPromise,
        listEngines(),
        listAllModelDownloads(),
      ]);

      if (reqIdRef.current !== requestId) {
        return;
      }

      if (machinesRes && machinesRes.items.length > 0) {
        setMachines(machinesRes.items);
        setMachinesAvailable(true);
        setSelectedMachineId((prev) => {
          if (prev && machinesRes.items.some((machine) => machine.id === prev)) {
            return prev;
          }
          const localMachine = machinesRes.items.find((machine) => machine.isLocal);
          return localMachine?.id ?? machinesRes.items[0]?.id ?? '';
        });
      } else {
        setMachines([]);
        setMachinesAvailable(false);
        setSelectedMachineId('');
      }

      setMachinesReady(true);
      setEngines(enginesRes.items);
      setDownloads(downloadsRes.items.filter((item) => item.status === 'succeeded'));
      setLoadStatus('ready');
    } catch (error) {
      if (reqIdRef.current !== requestId) {
        return;
      }
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true, state: { from: location } });
        return;
      }
      setMachinesReady(true);
      setRawError({ hasError: true, error });
      setLoadStatus('error');
    }
  }, [navigate, location]);

  useEffect(() => {
    void reload();
  }, [reload]);

  const loadError = useMemo(() => {
    if (!rawError.hasError) {
      return null;
    }
    const copy = getVerificationCopy(language);
    return mapVerificationErrorMessage(rawError.error, language, copy.generateForm.loadSetupError);
  }, [rawError, language]);

  return {
    loadStatus,
    machinesReady,
    loadError,
    machines,
    machinesAvailable,
    selectedMachineId,
    setSelectedMachineId,
    engines,
    downloads,
    reload,
  };
}
