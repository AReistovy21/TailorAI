import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ApiError } from '@/lib/http';
import { useT } from '@/lib/i18n';
import { listCatalogFamilies, listRunnableModels, searchCatalogModels } from '../api';
import { mapSetupErrorMessage } from '../format';
import type { CatalogModel, Family, FamilyId, KvBits, RunnableModel } from '../schemas';

export type CatalogMode = 'runnable' | 'catalog';
export type GatedFilter = 'all' | 'false' | 'true';
export type AsyncStatus = 'idle' | 'loading' | 'ready' | 'error';

export const DEFAULT_CONTEXT_LENGTH = 4096;
export const DEFAULT_KV_BITS: KvBits = 16;
export const RUNNABLE_PAGE_SIZE = 10;
export const CATALOG_PAGE_SIZE = 20;

export interface ScanSummary {
  total: number;
  scanned: number;
  skipped: number;
}

export interface UseCatalogBrowserResult {
  families: Family[];
  familiesStatus: AsyncStatus;
  familiesError: string | null;
  selectedFamily: FamilyId | null;
  selectFamily: (family: FamilyId) => void;
  reloadFamilies: () => Promise<void>;

  mode: CatalogMode;
  setMode: (mode: CatalogMode) => void;

  context: number;
  kvBits: KvBits;
  applyRunnableParams: (context: number, kvBits: KvBits) => void;

  searchQuery: string;
  gatedFilter: GatedFilter;
  applyCatalogFilters: (q: string, gated: GatedFilter) => void;

  offset: number;
  setOffset: (offset: number) => void;

  modelsStatus: AsyncStatus;
  modelsError: string | null;
  runnableModels: RunnableModel[];
  catalogModels: CatalogModel[];
  scanSummary: ScanSummary | null;
  catalogTotal: number;
  reloadModels: () => Promise<void>;
}

export function useCatalogBrowser(): UseCatalogBrowserResult {
  const navigate = useNavigate();
  const t = useT();

  const [families, setFamilies] = useState<Family[]>([]);
  const [familiesStatus, setFamiliesStatus] = useState<AsyncStatus>('loading');
  const [familiesErrorVal, setFamiliesErrorVal] = useState<unknown>(null);
  const [hasFamiliesError, setHasFamiliesError] = useState(false);
  const [selectedFamily, setSelectedFamily] = useState<FamilyId | null>(null);

  const [mode, setModeState] = useState<CatalogMode>('runnable');
  const [context, setContext] = useState<number>(DEFAULT_CONTEXT_LENGTH);
  const [kvBits, setKvBits] = useState<KvBits>(DEFAULT_KV_BITS);
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [gatedFilter, setGatedFilter] = useState<GatedFilter>('all');
  const [offset, setOffset] = useState<number>(0);

  const [modelsStatus, setModelsStatus] = useState<AsyncStatus>('idle');
  const [modelsErrorVal, setModelsErrorVal] = useState<unknown>(null);
  const [hasModelsError, setHasModelsError] = useState(false);
  const [runnableModels, setRunnableModels] = useState<RunnableModel[]>([]);
  const [catalogModels, setCatalogModels] = useState<CatalogModel[]>([]);
  const [scanSummary, setScanSummary] = useState<ScanSummary | null>(null);
  const [catalogTotal, setCatalogTotal] = useState<number>(0);

  const modelsRequestSeq = useRef(0);

  const loadFamilies = useCallback(async () => {
    setFamiliesStatus('loading');
    setHasFamiliesError(false);
    setFamiliesErrorVal(null);
    try {
      const response = await listCatalogFamilies();
      setFamilies(response.items);
      setFamiliesStatus('ready');
      setSelectedFamily((prev) => {
        if (prev && response.items.some((item) => item.id === prev)) {
          return prev;
        }
        return response.items[0]?.id ?? null;
      });
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setFamiliesErrorVal(error);
      setHasFamiliesError(true);
      setFamiliesStatus('error');
    }
  }, [navigate]);

  useEffect(() => {
    void loadFamilies();
  }, [loadFamilies]);

  const loadModels = useCallback(async () => {
    if (!selectedFamily) {
      setModelsStatus('idle');
      setRunnableModels([]);
      setCatalogModels([]);
      setScanSummary(null);
      setCatalogTotal(0);
      return;
    }

    const requestId = ++modelsRequestSeq.current;
    setModelsStatus('loading');
    setHasModelsError(false);
    setModelsErrorVal(null);

    try {
      if (mode === 'runnable') {
        const result = await listRunnableModels({
          family: selectedFamily,
          context,
          kvBits,
          limit: RUNNABLE_PAGE_SIZE,
          offset,
        });
        if (modelsRequestSeq.current !== requestId) {
          return;
        }
        setRunnableModels(result.items);
        setCatalogModels([]);
        setScanSummary({
          total: result.total,
          scanned: result.scanned,
          skipped: result.skipped,
        });
        setCatalogTotal(result.total);
        setModelsStatus('ready');
      } else {
        const gatedParam = gatedFilter === 'all' ? undefined : gatedFilter === 'true';
        const result = await searchCatalogModels({
          family: selectedFamily,
          q: searchQuery,
          gated: gatedParam,
          limit: CATALOG_PAGE_SIZE,
          offset,
        });
        if (modelsRequestSeq.current !== requestId) {
          return;
        }
        setCatalogModels(result.items);
        setRunnableModels([]);
        setScanSummary(null);
        setCatalogTotal(result.total);
        setModelsStatus('ready');
      }
    } catch (error) {
      if (modelsRequestSeq.current !== requestId) {
        return;
      }
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setModelsErrorVal(error);
      setHasModelsError(true);
      setModelsStatus('error');
    }
  }, [selectedFamily, mode, context, kvBits, searchQuery, gatedFilter, offset, navigate]);

  useEffect(() => {
    void loadModels();
  }, [loadModels]);

  const selectFamily = useCallback((family: FamilyId) => {
    setSelectedFamily(family);
    setOffset(0);
  }, []);

  const setMode = useCallback((nextMode: CatalogMode) => {
    setModeState(nextMode);
    setOffset(0);
  }, []);

  const applyRunnableParams = useCallback((nextContext: number, nextKvBits: KvBits) => {
    setContext(nextContext);
    setKvBits(nextKvBits);
    setOffset(0);
  }, []);

  const applyCatalogFilters = useCallback((nextQuery: string, nextGated: GatedFilter) => {
    setSearchQuery(nextQuery);
    setGatedFilter(nextGated);
    setOffset(0);
  }, []);

  const familiesError = hasFamiliesError
    ? mapSetupErrorMessage(familiesErrorVal, t.setup.familiesErrorFallback, t)
    : null;
  const modelsError = hasModelsError
    ? mapSetupErrorMessage(modelsErrorVal, t.setup.modelsErrorFallback, t)
    : null;

  return {
    families,
    familiesStatus,
    familiesError,
    selectedFamily,
    selectFamily,
    reloadFamilies: loadFamilies,
    mode,
    setMode,
    context,
    kvBits,
    applyRunnableParams,
    searchQuery,
    gatedFilter,
    applyCatalogFilters,
    offset,
    setOffset,
    modelsStatus,
    modelsError,
    runnableModels,
    catalogModels,
    scanSummary,
    catalogTotal,
    reloadModels: loadModels,
  };
}
