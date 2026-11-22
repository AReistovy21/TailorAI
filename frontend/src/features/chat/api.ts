import { type JobRead, jobReadSchema } from '@/features/jobs/api';
import { apiRequest, apiRequestVoid } from '@/lib/http';
import {
  type EngineSessionList,
  engineSessionListSchema,
  type FitEstimate,
  fitEstimateSchema,
  type GenerationCreateInput,
  generationCreateSchema,
  type SessionCreateInput,
  sessionCreateSchema,
} from './schemas';

export interface GetFitEstimateParams {
  modelId: string;
  weightFile?: string;
  context?: number;
  machineId?: string;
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
