import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { getColabSpecs } from '../api';
import type { ColabGpuAccelerator } from '../schemas';
import { extractEligibleColabGpus } from './useColabGpu';

export type ColabSpecsStatus =
  | 'idle'
  | 'loading'
  | 'ready'
  | 'unreachable'
  | 'not_connected'
  | 'error';

export interface UseColabSpecsOptions {
  enabled: boolean;
  onNotConnected?: () => void;
}

export interface UseColabSpecsResult {
  status: ColabSpecsStatus;
  eligibleGpus: ColabGpuAccelerator[];
  errorMessage: string | null;
  refresh: () => Promise<void>;
}

export function useColabSpecs({
  enabled,
  onNotConnected,
}: UseColabSpecsOptions): UseColabSpecsResult {
  const navigate = useNavigate();
  const location = useLocation();
  const t = useT();

  const [status, setStatus] = useState<ColabSpecsStatus>(enabled ? 'loading' : 'idle');
  const [eligibleGpus, setEligibleGpus] = useState<ColabGpuAccelerator[]>([]);
  const [rawError, setRawError] = useState<{ hasError: boolean; error: unknown; forbidden: boolean }>({
    hasError: false,
    error: null,
    forbidden: false,
  });

  const reqIdRef = useRef(0);
  const onNotConnectedRef = useRef(onNotConnected);
  onNotConnectedRef.current = onNotConnected;

  const refresh = useCallback(async () => {
    if (!enabled) {
      return;
    }

    const requestId = ++reqIdRef.current;
    setStatus('loading');
    setRawError({ hasError: false, error: null, forbidden: false });

    try {
      const response = await getColabSpecs();
      if (reqIdRef.current !== requestId) {
        return;
      }

      if (!response.reachable) {
        setEligibleGpus([]);
        setStatus('unreachable');
        return;
      }

      setEligibleGpus(extractEligibleColabGpus(response.specs));
      setStatus('ready');
    } catch (error) {
      if (reqIdRef.current !== requestId) {
        return;
      }
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true, state: { from: location } });
        return;
      }
      if (
        error instanceof ApiError &&
        (error.status === 409 || error.code === 'colab_not_connected')
      ) {
        setEligibleGpus([]);
        setStatus('not_connected');
        onNotConnectedRef.current?.();
        return;
      }
      setEligibleGpus([]);
      setStatus('error');
      setRawError({
        hasError: true,
        error,
        forbidden:
          error instanceof ApiError && error.status === 403 && error.code !== 'csrf_invalid',
      });
    }
  }, [enabled, navigate, location]);

  useEffect(() => {
    if (!enabled) {
      reqIdRef.current += 1;
      setStatus('idle');
      setEligibleGpus([]);
      setRawError({ hasError: false, error: null, forbidden: false });
      return;
    }
    void refresh();
  }, [enabled, refresh]);

  const errorMessage = useMemo(() => {
    if (!rawError.hasError) {
      return null;
    }
    if (rawError.forbidden) {
      return t.errors.forbidden;
    }
    return mapDomainErrorMessage(rawError.error, t, t.machines.colab.specsLoadError);
  }, [rawError, t]);

  return {
    status,
    eligibleGpus,
    errorMessage,
    refresh,
  };
}
