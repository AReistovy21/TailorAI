import { type JobRead, jobReadSchema } from '@/features/jobs/api';
import { apiRequest } from '@/lib/http';
import {
  type ArtifactList,
  artifactListSchema,
  type QuantizationCreate,
  quantizationCreateSchema,
  type QuantizationOptionList,
  quantizationOptionListSchema,
  type QuantizationRunList,
  quantizationRunListSchema,
} from './schemas';

export interface ListQuantizationOptionsParams {
  engine: string;
  gpuArch?: string;
  machineId?: string;
}

export async function listQuantizationOptions(
  params: ListQuantizationOptionsParams,
): Promise<QuantizationOptionList> {
  const searchParams = new URLSearchParams({ engine: params.engine });
  if (params.gpuArch) {
    searchParams.set('gpuArch', params.gpuArch);
  }
  if (params.machineId) {
    searchParams.set('machineId', params.machineId);
  }
  return apiRequest(
    `/api/lab/quantizations/options?${searchParams.toString()}`,
    quantizationOptionListSchema,
    {
      method: 'GET',
      headers: { Accept: 'application/json' },
    },
  );
}

export async function startQuantization(input: QuantizationCreate): Promise<JobRead> {
  const payload = quantizationCreateSchema.parse(input);
  return apiRequest('/api/lab/quantizations', jobReadSchema, {
    method: 'POST',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export async function listArtifacts(limit = 20, offset = 0): Promise<ArtifactList> {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  return apiRequest(`/api/lab/artifacts?${query.toString()}`, artifactListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function listQuantizations(limit = 10, offset = 0): Promise<QuantizationRunList> {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  return apiRequest(`/api/lab/quantizations?${query.toString()}`, quantizationRunListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}
