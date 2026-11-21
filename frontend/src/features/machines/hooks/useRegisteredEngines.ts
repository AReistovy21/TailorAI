import { useCallback } from 'react';
import { listRegisteredEngines } from '../api';
import type { RegisteredEngine } from '../schemas';
import { type LabQueryStatus, useLabQuery } from './useLabQuery';

export type RegisteredEnginesStatus = LabQueryStatus;

export interface UseRegisteredEnginesResult {
  engines: RegisteredEngine[];
  status: RegisteredEnginesStatus;
  errorMessage: string | null;
  refresh: () => Promise<void>;
}

export function useRegisteredEngines(): UseRegisteredEnginesResult {
  const fetchRegisteredEngines = useCallback(async () => {
    const response = await listRegisteredEngines();
    return response.items;
  }, []);

  const { data, status, errorMessage, refresh } = useLabQuery(
    fetchRegisteredEngines,
    'Non hai i permessi per visualizzare i motori registrati.',
    'Impossibile caricare i motori registrati.',
  );

  return {
    engines: data ?? [],
    status,
    errorMessage,
    refresh,
  };
}
