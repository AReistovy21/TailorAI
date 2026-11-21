import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { listInstalledEngines } from '@/features/engines/api';
import type { InstalledEngine } from '@/features/engines/schemas';
import { ApiError } from '@/lib/http';

export type InstalledEnginesStatus = 'loading' | 'ready' | 'error';

export interface UseInstalledEnginesResult {
  engines: InstalledEngine[];
  status: InstalledEnginesStatus;
  errorMessage: string | null;
  refresh: () => Promise<void>;
}

export function useInstalledEngines(): UseInstalledEnginesResult {
  const navigate = useNavigate();
  const [engines, setEngines] = useState<InstalledEngine[]>([]);
  const [status, setStatus] = useState<InstalledEnginesStatus>('loading');
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setStatus('loading');
    setErrorMessage(null);
    try {
      const data = await listInstalledEngines();
      setEngines(data.items);
      setStatus('ready');
    } catch (error) {
      if (error instanceof ApiError) {
        if (error.status === 401) {
          navigate('/login', { replace: true });
          return;
        }
        if (error.status === 403) {
          setErrorMessage('Non hai i permessi per visualizzare i motori.');
          setStatus('error');
          return;
        }
        setErrorMessage(error.message);
        setStatus('error');
        return;
      }
      setErrorMessage('Impossibile caricare i motori installati.');
      setStatus('error');
    }
  }, [navigate]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return { engines, status, errorMessage, refresh };
}
