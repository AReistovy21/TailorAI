import type { z } from 'zod';
import { apiRequest, apiRequestVoid } from '@/lib/http';
import {
  type EngineSessionList,
  engineSessionListSchema,
  type FitEstimate,
  fitEstimateSchema,
  type GenerationCreateInput,
  generationCreateSchema,
  type JobRead,
  jobReadSchema,
  type ModelDownloadList,
  modelDownloadListSchema,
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

async function listModelDownloads(limit: number, offset: number): Promise<ModelDownloadList> {
  const query = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  return apiRequest(`/api/lab/models/downloads?${query.toString()}`, modelDownloadListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

const DOWNLOADS_PAGE_SIZE = 100;

/**
 * Loads downloaded models page by page (the API caps a page at 100) up to `cap` items.
 * `total` is the server count, so the caller can tell the user when the list is cut.
 */
export async function listAllModelDownloads(cap = 500): Promise<ModelDownloadList> {
  const items: ModelDownloadList['items'] = [];
  let total = 0;
  while (items.length < cap) {
    const page = await listModelDownloads(
      Math.min(DOWNLOADS_PAGE_SIZE, cap - items.length),
      items.length,
    );
    items.push(...page.items);
    total = page.total;
    if (page.items.length === 0 || items.length >= total) {
      break;
    }
  }
  return { items, total };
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

export function parseJsonPayload<T>(rawData: string, schema: z.ZodType<T>): T | null {
  try {
    const parsed: unknown = JSON.parse(rawData);
    const result = schema.safeParse(parsed);
    return result.success ? result.data : null;
  } catch {
    return null;
  }
}
