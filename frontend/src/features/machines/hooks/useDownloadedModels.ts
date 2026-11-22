import { useCallback, useState } from 'react';
import { listModelDownloads } from '@/features/downloads/api';
import type { ModelDownloadRead } from '@/features/downloads/schemas';
import { useT } from '@/lib/i18n';
import { type LabQueryStatus, useLabQuery } from './useLabQuery';

export const DOWNLOADED_MODELS_PAGE_SIZE = 50;

export type DownloadedModelsStatus = LabQueryStatus;

export interface UseDownloadedModelsResult {
  downloads: ModelDownloadRead[];
  total: number;
  offset: number;
  pageSize: number;
  setOffset: (nextOffset: number) => void;
  status: DownloadedModelsStatus;
  errorMessage: string | null;
  refresh: () => Promise<void>;
}

export function useDownloadedModels(): UseDownloadedModelsResult {
  const t = useT();
  const [offset, setOffset] = useState(0);

  const fetchDownloads = useCallback(
    () => listModelDownloads(DOWNLOADED_MODELS_PAGE_SIZE, offset),
    [offset],
  );

  const { data, status, errorMessage, refresh } = useLabQuery(
    fetchDownloads,
    t.machines.downloadedForbidden,
    t.machines.downloadedLoadError,
  );

  return {
    downloads: data?.items ?? [],
    total: data?.total ?? 0,
    offset,
    pageSize: DOWNLOADED_MODELS_PAGE_SIZE,
    setOffset,
    status,
    errorMessage,
    refresh,
  };
}
