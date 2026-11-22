import { useCallback } from 'react';
import { listMachines } from '../api';
import type { Machine } from '../schemas';
import { type LabQueryStatus, useLabQuery } from './useLabQuery';

export type MachinesStatus = LabQueryStatus;

export interface UseMachinesResult {
  machines: Machine[];
  status: MachinesStatus;
  errorMessage: string | null;
  refresh: () => Promise<void>;
}

export function useMachines(): UseMachinesResult {
  const fetchMachines = useCallback(async () => {
    const response = await listMachines();
    return response.items;
  }, []);

  const { data, status, errorMessage, refresh } = useLabQuery(
    fetchMachines,
    'Non hai i permessi per visualizzare le macchine.',
    'Impossibile caricare le macchine e il relativo inventario hardware.',
  );

  return {
    machines: data ?? [],
    status,
    errorMessage,
    refresh,
  };
}
