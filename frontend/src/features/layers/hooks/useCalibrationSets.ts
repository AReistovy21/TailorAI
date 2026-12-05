import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { ApiError, type ValidationErrorItem } from '@/lib/http';
import { useLanguage } from '@/lib/i18n';
import {
  createCalibrationSet,
  type LayersDomainError,
  listCalibrationSets,
  resolveLayersDomainError,
} from '../api';
import { getLayersCopy } from '../i18n';
import type { CalibrationSet, CalibrationSetCreate } from '../schemas';

export const CALIBRATION_PAGE_SIZE = 20;

export type CalibrationLoadStatus = 'loading' | 'ready' | 'error';

export interface UseCalibrationSetsResult {
  sets: CalibrationSet[];
  total: number;
  offset: number;
  pageSize: number;
  setOffset: (nextOffset: number) => void;
  status: CalibrationLoadStatus;
  isRefreshing: boolean;
  loadError: LayersDomainError | null;
  isCreating: boolean;
  createError: LayersDomainError | null;
  validationErrors: ValidationErrorItem[];
  refresh: () => Promise<void>;
  createSet: (input: CalibrationSetCreate) => Promise<CalibrationSet | null>;
  clearCreateErrors: () => void;
}

export function useCalibrationSets(): UseCalibrationSetsResult {
  const navigate = useNavigate();
  const location = useLocation();
  const { language } = useLanguage();
  const copy = useMemo(() => getLayersCopy(language), [language]);

  const [sets, setSets] = useState<CalibrationSet[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [status, setStatus] = useState<CalibrationLoadStatus>('loading');
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [rawLoadError, setRawLoadError] = useState<unknown>(null);
  const [hasLoadError, setHasLoadError] = useState(false);

  const [isCreating, setIsCreating] = useState(false);
  const [rawCreateError, setRawCreateError] = useState<unknown>(null);
  const [hasCreateError, setHasCreateError] = useState(false);
  const [validationErrors, setValidationErrors] = useState<ValidationErrorItem[]>([]);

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
      setHasLoadError(false);
      setRawLoadError(null);

      try {
        const res = await listCalibrationSets(CALIBRATION_PAGE_SIZE, targetOffset);
        if (reqIdRef.current !== requestId) {
          return;
        }
        hasLoadedRef.current = true;
        setSets(res.items);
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
        setHasLoadError(true);
        setRawLoadError(error);
      }
    },
    [navigate, location],
  );

  useEffect(() => {
    void loadPage(offset);
  }, [offset, loadPage]);

  const refresh = useCallback(() => loadPage(offset), [loadPage, offset]);

  const clearCreateErrors = useCallback(() => {
    setHasCreateError(false);
    setRawCreateError(null);
    setValidationErrors([]);
  }, []);

  const createSet = useCallback(
    async (input: CalibrationSetCreate): Promise<CalibrationSet | null> => {
      setIsCreating(true);
      setHasCreateError(false);
      setRawCreateError(null);
      setValidationErrors([]);

      try {
        const created = await createCalibrationSet(input);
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
        if (
          error instanceof ApiError &&
          error.validationErrors &&
          error.validationErrors.length > 0
        ) {
          setValidationErrors(error.validationErrors);
          return null;
        }
        setHasCreateError(true);
        setRawCreateError(error);
        return null;
      } finally {
        setIsCreating(false);
      }
    },
    [loadPage, location, navigate, offset],
  );

  const loadError = useMemo(
    () =>
      hasLoadError
        ? resolveLayersDomainError(rawLoadError, copy, copy.calibration.loadErrorFallback)
        : null,
    [hasLoadError, rawLoadError, copy],
  );

  const createError = useMemo(
    () =>
      hasCreateError
        ? resolveLayersDomainError(rawCreateError, copy, copy.calibration.createErrorFallback)
        : null,
    [hasCreateError, rawCreateError, copy],
  );

  return {
    sets,
    total,
    offset,
    pageSize: CALIBRATION_PAGE_SIZE,
    setOffset,
    status,
    isRefreshing,
    loadError,
    isCreating,
    createError,
    validationErrors,
    refresh,
    createSet,
    clearCreateErrors,
  };
}
