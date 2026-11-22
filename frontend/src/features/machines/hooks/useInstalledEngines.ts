import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { listInstalledEngines } from '@/features/engines/api';
import type { InstalledEngine } from '@/features/engines/schemas';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';

export type InstalledEnginesStatus = 'loading' | 'ready' | 'error';

export interface UseInstalledEnginesResult {
  engines: InstalledEngine[];
  status: InstalledEnginesStatus;
  errorMessage: string | null;
  refresh: () => Promise<void>;
}

export function useInstalledEngines(): UseInstalledEnginesResult {
  const navigate = useNavigate();
  const t = useT();
  const [engines, setEngines] = useState<InstalledEngine[]>([]);
  const [status, setStatus] = useState<InstalledEnginesStatus>('loading');
  const [errorVal, setErrorVal] = useState<unknown>(null);
  const [hasError, setHasError] = useState(false);

  const refresh = useCallback(async () => {
    setStatus('loading');
    setHasError(false);
    setErrorVal(null);
    try {
      const data = await listInstalledEngines();
      setEngines(data.items);
      setStatus('ready');
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setErrorVal(error);
      setHasError(true);
      setStatus('error');
    }
  }, [navigate]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  let errorMessage: string | null = null;
  if (hasError) {
    if (errorVal instanceof ApiError && errorVal.status === 403) {
      errorMessage = t.machines.installedEnginesForbidden;
    } else {
      errorMessage = mapDomainErrorMessage(errorVal, t, t.machines.installedEnginesLoadError);
    }
  }

  return { engines, status, errorMessage, refresh };
}
