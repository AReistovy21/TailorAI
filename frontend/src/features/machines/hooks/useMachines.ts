import { useCallback } from 'react';
import { useT } from '@/lib/i18n';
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
  const t = useT();
  const fetchMachines = useCallback(async () => {
    const response = await listMachines();
    return response.items;
  }, []);

  const { data, status, errorMessage, refresh } = useLabQuery(
    fetchMachines,
    t.machines.hardwareForbidden,
    t.machines.hardwareLoadError,
  );

  return {
    machines: data ?? [],
    status,
    errorMessage,
    refresh,
  };
}
