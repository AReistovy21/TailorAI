import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { ApiError } from '@/lib/http';
import {
  importTrainingDataset,
  type ImportTrainingDatasetInput,
  listTrainingDatasets,
} from '../api';
import { mapTrainingErrorMessage, useTrainingT } from '../i18n';
import type { TrainingDataset } from '../schemas';
import type { TrainingErrorState } from './useTrainingSetup';

export const DATASETS_PAGE_SIZE = 10;

export type DatasetsLoadStatus = 'loading' | 'ready' | 'error';

export interface UseTrainingDatasetsResult {
  datasets: TrainingDataset[];
  total: number;
  offset: number;
  pageSize: number;
  setOffset: (nextOffset: number) => void;
  status: DatasetsLoadStatus;
  isRefreshing: boolean;
  error: TrainingErrorState | null;
  isImporting: boolean;
  importError: TrainingErrorState | null;
  clearImportError: () => void;
  importDataset: (input: ImportTrainingDatasetInput) => Promise<TrainingDataset | null>;
  refresh: () => Promise<void>;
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

export function useTrainingDatasets(): UseTrainingDatasetsResult {
  const navigate = useNavigate();
  const location = useLocation();
  const { t, tt } = useTrainingT();

  const [datasets, setDatasets] = useState<TrainingDataset[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [status, setStatus] = useState<DatasetsLoadStatus>('loading');
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [rawLoadError, setRawLoadError] = useState<RawErrorSource>(EMPTY_RAW_ERROR);

  const [isImporting, setIsImporting] = useState(false);
  const [rawImportError, setRawImportError] = useState<RawErrorSource>(EMPTY_RAW_ERROR);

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
      setRawLoadError(EMPTY_RAW_ERROR);

      try {
        const res = await listTrainingDatasets(DATASETS_PAGE_SIZE, targetOffset);
        if (reqIdRef.current !== requestId) {
          return;
        }
        hasLoadedRef.current = true;
        setDatasets(res.items);
        setTotal(res.total);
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
        setRawLoadError(toRawError(error));
      }
    },
    [navigate, location],
  );

  useEffect(() => {
    void loadPage(offset);
  }, [offset, loadPage]);

  const refresh = useCallback(() => loadPage(offset), [loadPage, offset]);

  const clearImportError = useCallback(() => {
    setRawImportError(EMPTY_RAW_ERROR);
  }, []);

  const importDataset = useCallback(
    async (input: ImportTrainingDatasetInput): Promise<TrainingDataset | null> => {
      setIsImporting(true);
      setRawImportError(EMPTY_RAW_ERROR);

      try {
        const created = await importTrainingDataset(input);
        if (offset === 0) {
          await loadPage(0);
        } else {
          setOffset(0);
        }
        return created;
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true, state: { from: location } });
          return null;
        }
        setRawImportError(toRawError(error));
        return null;
      } finally {
        setIsImporting(false);
      }
    },
    [offset, loadPage, navigate, location],
  );

  const error = useMemo<TrainingErrorState | null>(() => {
    if (!rawLoadError.hasError) {
      return null;
    }
    if (rawLoadError.forbidden) {
      return { code: 'forbidden', message: t.errors.forbidden, serverMessage: null };
    }
    const err = rawLoadError.error;
    return {
      code: err instanceof ApiError ? err.code : null,
      message: mapTrainingErrorMessage(err, t, tt, tt.datasets.loadErrorFallback),
      serverMessage: err instanceof ApiError && err.code !== 'http_error' ? err.message : null,
    };
  }, [rawLoadError, t, tt]);

  const importError = useMemo<TrainingErrorState | null>(() => {
    if (!rawImportError.hasError) {
      return null;
    }
    if (rawImportError.forbidden) {
      return { code: 'forbidden', message: t.errors.forbidden, serverMessage: null };
    }
    const err = rawImportError.error;
    return {
      code: err instanceof ApiError ? err.code : null,
      message: mapTrainingErrorMessage(err, t, tt, tt.datasets.importErrorFallback),
      serverMessage: err instanceof ApiError && err.code !== 'http_error' ? err.message : null,
    };
  }, [rawImportError, t, tt]);

  return {
    datasets,
    total,
    offset,
    pageSize: DATASETS_PAGE_SIZE,
    setOffset,
    status,
    isRefreshing,
    error,
    isImporting,
    importError,
    clearImportError,
    importDataset,
    refresh,
  };
}
