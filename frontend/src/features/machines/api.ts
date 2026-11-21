import { apiRequest } from '@/lib/http';
import {
  type Compatibility,
  compatibilitySchema,
  type InstalledEngine,
  installedEngineListSchema,
  type InstalledEngineList,
  installedEngineSchema,
  type LocalEngineUploadInput,
  type MachineList,
  machineListSchema,
  type ModelDownloadList,
  modelDownloadListSchema,
  type RegisteredEngineList,
  registeredEngineListSchema,
} from './schemas';

export interface CheckCompatibilityParams {
  engine: string;
  weightFile: string;
  gpuArch?: string;
  machineId?: string;
}

export async function listMachines(): Promise<MachineList> {
  return apiRequest('/api/lab/machines', machineListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function listRegisteredEngines(machineId?: string): Promise<RegisteredEngineList> {
  const query = machineId ? `?${new URLSearchParams({ machineId }).toString()}` : '';
  return apiRequest(`/api/lab/engines${query}`, registeredEngineListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function checkCompatibility(params: CheckCompatibilityParams): Promise<Compatibility> {
  const searchParams = new URLSearchParams({
    engine: params.engine,
    weightFile: params.weightFile,
  });
  if (params.gpuArch) {
    searchParams.set('gpuArch', params.gpuArch);
  }
  if (params.machineId) {
    searchParams.set('machineId', params.machineId);
  }
  return apiRequest(`/api/lab/compatibility?${searchParams.toString()}`, compatibilitySchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function listInstalledEngines(): Promise<InstalledEngineList> {
  return apiRequest('/api/lab/engine-manager/installed', installedEngineListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function listModelDownloads(limit = 50, offset = 0): Promise<ModelDownloadList> {
  const query = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  return apiRequest(`/api/lab/models/downloads?${query.toString()}`, modelDownloadListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function uploadLocalEngine(input: LocalEngineUploadInput): Promise<InstalledEngine> {
  const formData = new FormData();
  formData.append('name', input.name);

  for (const format of input.supportedFormats) {
    formData.append('supportedFormats', format);
  }

  formData.append('presetType', input.presetType);
  formData.append('executable', input.executable);

  if (input.presetType === 'custom') {
    for (const arg of input.customArgs) {
      formData.append('customArgs', arg);
    }
  }

  for (const file of input.files) {
    formData.append('files', file);
  }

  return apiRequest('/api/lab/engine-manager/local/upload', installedEngineSchema, {
    method: 'POST',
    headers: { Accept: 'application/json' },
    body: formData,
  });
}
