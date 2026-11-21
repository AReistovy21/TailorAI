import { apiRequest } from '@/lib/http';
import {
  type InstalledEngineList,
  installedEngineListSchema,
  type RegisteredEngineList,
  registeredEngineListSchema,
} from './schemas';

export async function listEngines(machineId?: string): Promise<RegisteredEngineList> {
  const query = machineId ? `?${new URLSearchParams({ machineId }).toString()}` : '';
  return apiRequest(`/api/lab/engines${query}`, registeredEngineListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function listInstalledEngines(modelFormat?: string): Promise<InstalledEngineList> {
  const query = modelFormat ? `?${new URLSearchParams({ modelFormat }).toString()}` : '';
  return apiRequest(`/api/lab/engine-manager/installed${query}`, installedEngineListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}
