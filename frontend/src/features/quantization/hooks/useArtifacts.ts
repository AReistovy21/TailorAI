import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { listArtifacts } from '../api';
import type { Artifact } from '../schemas';

export const ARTIFACTS_PAGE_SIZE = 20;

export type ArtifactsLoadStatus = 'loading' | 'ready' | 'error';

export interface ArtifactsErrorState {
  code: string | null;
  message: string;
}

export interface UseArtifactsResult {
  artifacts: Artifact[];
  total: number;
  offset: number;
  pageSize: number;
  setOffset: (nextOffset: number) => void;
  status: ArtifactsLoadStatus;
  isRefreshing: boolean;
  error: ArtifactsErrorState | null;
  refresh: () => Promise<void>;
  resetAndRefresh: () => Promise<void>;
}

export function useArtifacts(): UseArtifactsResult {
  const navigate = useNavigate();
  const location = useLocation();
  const t = useT();

  const [artifacts, setArtifacts] = useState<Artifact[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [status, setStatus] = useState<ArtifactsLoadStatus>('loading');
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [errorSource, setErrorSource] = useState<{
    hasError: boolean;
    error: unknown;
    forbidden: boolean;
  }>({ hasError: false, error: null, forbidden: false });

  const reqIdRef = useRef(0);
  const hasLoadedRef = useRef(false);

  const loadPage = useCallback(
    async (targetOffset: number) => {
      const requestId = ++reqIdRef.current;
      if (hasLoadedRef.current) {
        setIsRefreshing(true);
      } else {
        setStatus('loading');
      }
      setErrorSource({ hasError: false, error: null, forbidden: false });

      try {
        const data = await listArtifacts(ARTIFACTS_PAGE_SIZE, targetOffset);
        if (reqIdRef.current !== requestId) {
          return;
        }
        hasLoadedRef.current = true;
        setArtifacts(data.items);
        setTotal(data.total);
        setStatus('ready');
        setIsRefreshing(false);
      } catch (error) {
        if (reqIdRef.current !== requestId) {
          return;
        }
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true, state: { from: location } });
          return;
        }
        hasLoadedRef.current = false;
        setIsRefreshing(false);
        setStatus('error');
        setErrorSource({
          hasError: true,
          error,
          forbidden: error instanceof ApiError && error.status === 403,
        });
      }
    },
    [navigate, location],
  );

  useEffect(() => {
    void loadPage(offset);
  }, [offset, loadPage]);

  const refresh = useCallback(() => loadPage(offset), [loadPage, offset]);

  const resetAndRefresh = useCallback(async () => {
    if (offset === 0) {
      await loadPage(0);
      return;
    }
    setOffset(0);
  }, [offset, loadPage]);

  const error = useMemo<ArtifactsErrorState | null>(() => {
    if (!errorSource.hasError) {
      return null;
    }
    if (errorSource.forbidden) {
      return { code: 'forbidden', message: t.errors.forbidden };
    }
    const err = errorSource.error;
    return {
      code: err instanceof ApiError ? err.code : null,
      message: mapDomainErrorMessage(err, t, t.quantization.artifactsLoadError),
    };
  }, [errorSource, t]);

  return {
    artifacts,
    total,
    offset,
    pageSize: ARTIFACTS_PAGE_SIZE,
    setOffset,
    status,
    isRefreshing,
    error,
    refresh,
    resetAndRefresh,
  };
}
