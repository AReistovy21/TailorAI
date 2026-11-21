import type { z } from 'zod';
import { apiRequest } from '@/lib/http';
import {
  type CatalogModelList,
  catalogModelListSchema,
  type FamilyId,
  type FamilyList,
  familyListSchema,
  type FitEstimate,
  fitEstimateSchema,
  type JobRead,
  jobReadSchema,
  type KvBits,
  type ModelDownloadCreate,
  modelDownloadCreateSchema,
  type ModelDownloadRead,
  modelDownloadReadSchema,
  type ModelRequirements,
  modelRequirementsSchema,
  type RunnableModelList,
  runnableModelListSchema,
} from './schemas';

export interface SearchCatalogModelsParams {
  family: FamilyId;
  q?: string;
  gated?: boolean;
  limit?: number;
  offset?: number;
}

export interface ListRunnableModelsParams {
  family: FamilyId;
  context?: number;
  kvBits?: KvBits;
  machineId?: string;
  limit?: number;
  offset?: number;
}

export interface GetFitEstimateParams {
  modelId: string;
  weightFile?: string;
  context?: number;
  kvBits?: KvBits;
  machineId?: string;
}

export async function listCatalogFamilies(): Promise<FamilyList> {
  return apiRequest('/api/lab/catalog/families', familyListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function searchCatalogModels(
  params: SearchCatalogModelsParams,
): Promise<CatalogModelList> {
  const query = new URLSearchParams({ family: params.family });
  if (params.q && params.q.trim().length > 0) {
    query.set('q', params.q.trim());
  }
  if (params.gated !== undefined) {
    query.set('gated', String(params.gated));
  }
  if (params.limit !== undefined) {
    query.set('limit', String(params.limit));
  }
  if (params.offset !== undefined) {
    query.set('offset', String(params.offset));
  }

  return apiRequest(`/api/lab/catalog/models?${query.toString()}`, catalogModelListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function listRunnableModels(
  params: ListRunnableModelsParams,
): Promise<RunnableModelList> {
  const query = new URLSearchParams({ family: params.family });
  if (params.context !== undefined) {
    query.set('context', String(params.context));
  }
  if (params.kvBits !== undefined) {
    query.set('kvBits', String(params.kvBits));
  }
  if (params.machineId) {
    query.set('machineId', params.machineId);
  }
  if (params.limit !== undefined) {
    query.set('limit', String(params.limit));
  }
  if (params.offset !== undefined) {
    query.set('offset', String(params.offset));
  }

  return apiRequest(`/api/lab/first-start/models?${query.toString()}`, runnableModelListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function getModelRequirements(modelId: string): Promise<ModelRequirements> {
  const query = new URLSearchParams({ modelId });
  return apiRequest(`/api/lab/catalog/requirements?${query.toString()}`, modelRequirementsSchema, {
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
  if (params.kvBits !== undefined) {
    query.set('kvBits', String(params.kvBits));
  }
  if (params.machineId) {
    query.set('machineId', params.machineId);
  }

  return apiRequest(`/api/lab/fit?${query.toString()}`, fitEstimateSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function startModelDownload(input: ModelDownloadCreate): Promise<JobRead> {
  const payload = modelDownloadCreateSchema.parse(input);
  return apiRequest('/api/lab/models/downloads', jobReadSchema, {
    method: 'POST',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  });
}

export async function getModelDownload(downloadId: string): Promise<ModelDownloadRead> {
  return apiRequest(
    `/api/lab/models/downloads/${encodeURIComponent(downloadId)}`,
    modelDownloadReadSchema,
    {
      method: 'GET',
      headers: { Accept: 'application/json' },
    },
  );
}

export async function cancelDownloadJob(jobId: string): Promise<JobRead> {
  return apiRequest(`/api/lab/jobs/${encodeURIComponent(jobId)}/cancel`, jobReadSchema, {
    method: 'POST',
    headers: { Accept: 'application/json' },
  });
}

export function openDownloadJobStream(jobId: string): EventSource {
  return new EventSource(`/api/lab/jobs/${encodeURIComponent(jobId)}/stream`, {
    withCredentials: true,
  });
}

export function parseJobStreamPayload<T>(rawData: string, schema: z.ZodType<T>): T | null {
  try {
    const parsed: unknown = JSON.parse(rawData);
    const result = schema.safeParse(parsed);
    return result.success ? result.data : null;
  } catch {
    return null;
  }
}
