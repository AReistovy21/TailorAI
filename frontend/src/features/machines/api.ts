import { type InstalledEngine, installedEngineSchema } from '@/features/engines/schemas';
import { apiRequest, apiRequestVoid } from '@/lib/http';
import {
  type ColabOAuthStart,
  colabOAuthStartSchema,
  type ColabOAuthStatus,
  colabOAuthStatusSchema,
  type ColabSpecs,
  colabSpecsSchema,
  type Compatibility,
  compatibilitySchema,
  type LocalEngineUploadInput,
  type MachineList,
  machineListSchema,
  type MachineTargetJobType,
  type MachineTargetList,
  machineTargetListSchema,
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

export async function getColabOAuthStatus(): Promise<ColabOAuthStatus> {
  return apiRequest('/api/lab/machines/providers/colab/oauth/status', colabOAuthStatusSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function startColabOAuth(): Promise<ColabOAuthStart> {
  return apiRequest('/api/lab/machines/providers/colab/oauth/start', colabOAuthStartSchema, {
    method: 'POST',
    headers: { Accept: 'application/json' },
  });
}

export async function disconnectColabOAuth(): Promise<void> {
  return apiRequestVoid('/api/lab/machines/providers/colab/oauth', {
    method: 'DELETE',
    headers: { Accept: 'application/json' },
  });
}

export async function getColabSpecs(): Promise<ColabSpecs> {
  return apiRequest('/api/lab/machines/colab/specs', colabSpecsSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function listMachineTargets(
  jobType: MachineTargetJobType,
): Promise<MachineTargetList> {
  const query = new URLSearchParams({ jobType });
  return apiRequest(`/api/lab/machines/targets?${query.toString()}`, machineTargetListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}
