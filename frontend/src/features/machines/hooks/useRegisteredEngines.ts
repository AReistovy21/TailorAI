import { useCallback } from 'react';
import { listEngines } from '@/features/engines/api';
import type { RegisteredEngine } from '@/features/engines/schemas';
import { useT } from '@/lib/i18n';
import { type LabQueryStatus, useLabQuery } from './useLabQuery';

export type RegisteredEnginesStatus = LabQueryStatus;

export interface UseRegisteredEnginesResult {
  engines: RegisteredEngine[];
  status: RegisteredEnginesStatus;
  errorMessage: string | null;
  refresh: () => Promise<void>;
}

export function useRegisteredEngines(): UseRegisteredEnginesResult {
  const t = useT();
  const fetchRegisteredEngines = useCallback(async () => {
    const response = await listEngines();
    return response.items;
  }, []);

  const { data, status, errorMessage, refresh } = useLabQuery(
    fetchRegisteredEngines,
    t.machines.registeredForbidden,
    t.machines.registeredLoadError,
  );

  return {
    engines: data ?? [],
    status,
    errorMessage,
    refresh,
  };
}
