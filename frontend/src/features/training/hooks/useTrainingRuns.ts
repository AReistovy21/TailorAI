import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { ApiError } from '@/lib/http';
import { getTrainingRun, listTrainingRuns } from '../api';
import { mapTrainingErrorMessage, useTrainingT } from '../i18n';
import type { TrainingRun } from '../schemas';
import type { TrainingErrorState } from './useTrainingSetup';

export const RUNS_PAGE_SIZE = 10;

export type RunsLoadStatus = 'loading' | 'ready' | 'error';
export type RunDetailStatus = 'idle' | 'loading' | 'ready' | 'error';

export interface UseTrainingRunsResult {
  runs: TrainingRun[];
  total: number;
  offset: number;
  pageSize: number;
  setOffset: (nextOffset: number) => void;
  status: RunsLoadStatus;
  isRefreshing: boolean;
  error: TrainingErrorState | null;
  selectedRun: TrainingRun | null;
  detailStatus: RunDetailStatus;
  detailError: TrainingErrorState | null;
  inspectRun: (runId: string) => Promise<void>;
  clearSelectedRun: () => void;
  refresh: () => Promise<void>;
  resetAndRefresh: () => Promise<void>;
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

export function useTrainingRuns(): UseTrainingRunsResult {
  const navigate = useNavigate();
  const location = useLocation();
  const { t, tt } = useTrainingT();

  const [runs, setRuns] = useState<TrainingRun[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [status, setStatus] = useState<RunsLoadStatus>('loading');
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [rawListError, setRawListError] = useState<RawErrorSource>(EMPTY_RAW_ERROR);

  const [selectedRun, setSelectedRun] = useState<TrainingRun | null>(null);
  const [detailStatus, setDetailStatus] = useState<RunDetailStatus>('idle');
  const [rawDetailError, setRawDetailError] = useState<RawErrorSource>(EMPTY_RAW_ERROR);

  const listReqRef = useRef(0);
  const detailReqRef = useRef(0);
  const hasLoadedRef = useRef(false);

  const loadPage = useCallback(
    async (targetOffset: number) => {
      const requestId = ++listReqRef.current;
      if (hasLoadedRef.current) {
        setIsRefreshing(true);
      } else {
        setStatus('loading');
      }
      setRawListError(EMPTY_RAW_ERROR);

      try {
        const res = await listTrainingRuns(RUNS_PAGE_SIZE, targetOffset);
        if (listReqRef.current !== requestId) {
          return;
        }
        hasLoadedRef.current = true;
        setRuns(res.items);
        setTotal(res.total);
        setStatus('ready');
        setIsRefreshing(false);
      } catch (error) {
        if (listReqRef.current !== requestId) {
          return;
        }
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true, state: { from: location } });
          return;
        }
        hasLoadedRef.current = false;
        setIsRefreshing(false);
        setStatus('error');
        setRawListError(toRawError(error));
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

  const inspectRun = useCallback(
    async (runId: string) => {
      const requestId = ++detailReqRef.current;
      setDetailStatus('loading');
      setRawDetailError(EMPTY_RAW_ERROR);

      try {
        const run = await getTrainingRun(runId);
        if (detailReqRef.current !== requestId) {
          return;
        }
        setSelectedRun(run);
        setDetailStatus('ready');
      } catch (error) {
        if (detailReqRef.current !== requestId) {
          return;
        }
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true, state: { from: location } });
          return;
        }
        setDetailStatus('error');
        setRawDetailError(toRawError(error));
      }
    },
    [navigate, location],
  );

  const clearSelectedRun = useCallback(() => {
    setSelectedRun(null);
    setDetailStatus('idle');
    setRawDetailError(EMPTY_RAW_ERROR);
  }, []);

  const error = useMemo<TrainingErrorState | null>(() => {
    if (!rawListError.hasError) {
      return null;
    }
    if (rawListError.forbidden) {
      return { code: 'forbidden', message: t.errors.forbidden, serverMessage: null };
    }
    const err = rawListError.error;
    return {
      code: err instanceof ApiError ? err.code : null,
      message: mapTrainingErrorMessage(err, t, tt, tt.runs.loadErrorFallback),
      serverMessage: err instanceof ApiError && err.code !== 'http_error' ? err.message : null,
    };
  }, [rawListError, t, tt]);

  const detailError = useMemo<TrainingErrorState | null>(() => {
    if (!rawDetailError.hasError) {
      return null;
    }
    if (rawDetailError.forbidden) {
      return { code: 'forbidden', message: t.errors.forbidden, serverMessage: null };
    }
    const err = rawDetailError.error;
    return {
      code: err instanceof ApiError ? err.code : null,
      message: mapTrainingErrorMessage(err, t, tt, tt.runs.detailErrorFallback),
      serverMessage: err instanceof ApiError && err.code !== 'http_error' ? err.message : null,
    };
  }, [rawDetailError, t, tt]);

  return {
    runs,
    total,
    offset,
    pageSize: RUNS_PAGE_SIZE,
    setOffset,
    status,
    isRefreshing,
    error,
    selectedRun,
    detailStatus,
    detailError,
    inspectRun,
    clearSelectedRun,
    refresh,
    resetAndRefresh,
  };
}
