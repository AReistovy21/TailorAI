import type { z } from 'zod';
import { apiRequest, apiRequestVoid } from '@/lib/http';
import {
  type EngineSessionList,
  engineSessionListSchema,
  type FitEstimate,
  fitEstimateSchema,
  type GenerationCreateInput,
  generationCreateSchema,
  type InstalledEngineList,
  installedEngineListSchema,
  type JobRead,
  jobReadSchema,
  type ModelDownloadList,
  modelDownloadListSchema,
  type RegisteredEngineList,
  registeredEngineListSchema,
  type SessionCreateInput,
  sessionCreateSchema,
} from './schemas';

export interface GetFitEstimateParams {
  modelId: string;
  weightFile?: string;
  context?: number;
  machineId?: string;
}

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

export async function listEngineSessions(): Promise<EngineSessionList> {
  return apiRequest('/api/lab/engine-manager/sessions', engineSessionListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function startEngineSession(input: SessionCreateInput): Promise<JobRead> {
  const payload = sessionCreateSchema.parse(input);
  return apiRequest('/api/lab/engine-manager/sessions', jobReadSchema, {
    method: 'POST',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  });
}

export async function stopEngineSession(sessionId: string): Promise<void> {
  return apiRequestVoid(`/api/lab/engine-manager/sessions/${encodeURIComponent(sessionId)}`, {
    method: 'DELETE',
    headers: { Accept: 'application/json' },
  });
}

export async function listModelDownloads(limit = 100, offset = 0): Promise<ModelDownloadList> {
  const query = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  return apiRequest(`/api/lab/models/downloads?${query.toString()}`, modelDownloadListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function getFitEstimate(params: GetFitEstimateParams): Promise<FitEstimate> {
  const query = new URLSearchParams({ modelId: params.modelId });
  if (params.weightFile) {
    query.set('weightFile', params.weightFile);
  }
  if (params.context !== undefined) {
    query.set('context', String(params.context));
  }
  if (params.machineId) {
    query.set('machineId', params.machineId);
  }

  return apiRequest(`/api/lab/fit?${query.toString()}`, fitEstimateSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function startGeneration(input: GenerationCreateInput): Promise<JobRead> {
  const payload = generationCreateSchema.parse(input);
  return apiRequest('/api/lab/generate', jobReadSchema, {
    method: 'POST',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  });
}

export async function cancelGenerationJob(jobId: string): Promise<JobRead> {
  return apiRequest(`/api/lab/jobs/${encodeURIComponent(jobId)}/cancel`, jobReadSchema, {
    method: 'POST',
    headers: { Accept: 'application/json' },
  });
}

export function openJobStream(jobId: string): EventSource {
  return new EventSource(`/api/lab/jobs/${encodeURIComponent(jobId)}/stream`, {
    withCredentials: true,
  });
}

export function parseJsonPayload<T>(rawData: string, schema: z.ZodType<T>): T | null {
  try {
    const parsed: unknown = JSON.parse(rawData);
    const result = schema.safeParse(parsed);
    return result.success ? result.data : null;
  } catch {
    return null;
  }
}
