import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ApiError } from '@/lib/http';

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
  const [data, setData] = useState<T | null>(null);
  const [status, setStatus] = useState<LabQueryStatus>('loading');
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setStatus('loading');
    setErrorMessage(null);
    try {
      const next = await fetcher();
      setData(next);
      setStatus('ready');
    } catch (error) {
      if (error instanceof ApiError) {
        if (error.status === 401) {
          navigate('/login', { replace: true });
          return;
        }
        if (error.status === 403) {
          setErrorMessage(forbiddenMessage);
          setStatus('error');
          return;
        }
        setErrorMessage(error.message);
        setStatus('error');
        return;
      }
      setErrorMessage(fallbackMessage);
      setStatus('error');
    }
  }, [fetcher, forbiddenMessage, fallbackMessage, navigate]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return { data, status, errorMessage, refresh };
}
