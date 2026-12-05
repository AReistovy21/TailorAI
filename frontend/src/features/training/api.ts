import { type JobRead, jobReadSchema } from '@/features/jobs/api';
import { apiRequest } from '@/lib/http';
import {
  type TrainingCreate,
  trainingCreateSchema,
  type TrainingDataset,
  trainingDatasetSchema,
  type TrainingDatasetList,
  trainingDatasetListSchema,
  type TrainingGate,
  trainingGateSchema,
  type TrainingMethod,
  type TrainingRun,
  trainingRunSchema,
  type TrainingRunList,
  trainingRunListSchema,
} from './schemas';

export async function getTrainingGate(
  method: TrainingMethod,
  machineId?: string,
): Promise<TrainingGate> {
  const params = new URLSearchParams({ method });
  if (machineId && machineId.trim().length > 0) {
    params.set('machineId', machineId.trim());
  }
  return apiRequest(`/api/lab/training/gate?${params.toString()}`, trainingGateSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export interface ImportTrainingDatasetInput {
  file: File;
  name?: string;
}

export async function importTrainingDataset(
  input: ImportTrainingDatasetInput,
): Promise<TrainingDataset> {
  const formData = new FormData();
  formData.append('file', input.file);
  const trimmedName = input.name?.trim();
  if (trimmedName && trimmedName.length > 0) {
    formData.append('name', trimmedName);
  }
  return apiRequest('/api/lab/training-datasets', trainingDatasetSchema, {
    method: 'POST',
    headers: { Accept: 'application/json' },
    body: formData,
  });
}

export async function listTrainingDatasets(
  limit = 20,
  offset = 0,
): Promise<TrainingDatasetList> {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  return apiRequest(`/api/lab/training-datasets?${params.toString()}`, trainingDatasetListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function startTrainingRun(input: TrainingCreate): Promise<JobRead> {
  const payload = trainingCreateSchema.parse(input);
  return apiRequest('/api/lab/training-runs', jobReadSchema, {
    method: 'POST',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export async function listTrainingRuns(limit = 20, offset = 0): Promise<TrainingRunList> {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  return apiRequest(`/api/lab/training-runs?${params.toString()}`, trainingRunListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function getTrainingRun(runId: string): Promise<TrainingRun> {
  return apiRequest(
    `/api/lab/training-runs/${encodeURIComponent(runId)}`,
    trainingRunSchema,
    {
      method: 'GET',
      headers: { Accept: 'application/json' },
    },
  );
}
