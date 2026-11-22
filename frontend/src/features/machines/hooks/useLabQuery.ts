import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';

export type LabQueryStatus = 'loading' | 'ready' | 'error';

export interface UseLabQueryResult<T> {
  data: T | null;
  status: LabQueryStatus;
  errorMessage: string | null;
  refresh: () => Promise<void>;
}

export function useLabQuery<T>(
  fetcher: () => Promise<T>,
  forbiddenMessage: string,
  fallbackMessage: string,
): UseLabQueryResult<T> {
  const navigate = useNavigate();
  const t = useT();
  const [data, setData] = useState<T | null>(null);
  const [status, setStatus] = useState<LabQueryStatus>('loading');
  const [errorVal, setErrorVal] = useState<unknown>(null);
  const [hasError, setHasError] = useState(false);

  const refresh = useCallback(async () => {
    setStatus('loading');
    setHasError(false);
    setErrorVal(null);
    try {
      const next = await fetcher();
      setData(next);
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
  }, [fetcher, navigate]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  let errorMessage: string | null = null;
  if (hasError) {
    if (errorVal instanceof ApiError && errorVal.status === 403) {
      errorMessage = forbiddenMessage;
    } else {
      errorMessage = mapDomainErrorMessage(errorVal, t, fallbackMessage);
    }
  }

  return { data, status, errorMessage, refresh };
}
