import { apiRequest, apiRequestVoid } from '@/lib/http';
import {
  type InferenceProfile,
  type InferenceProfileCreate,
  inferenceProfileCreateSchema,
  type InferenceProfileList,
  inferenceProfileListSchema,
  inferenceProfileSchema,
  type InferenceProfileUpdate,
  inferenceProfileUpdateSchema,
} from './schemas';

export async function listInferenceProfiles(
  limit = 20,
  offset = 0,
): Promise<InferenceProfileList> {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  return apiRequest(`/api/lab/inference-profiles?${query.toString()}`, inferenceProfileListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function getInferenceProfile(profileId: string): Promise<InferenceProfile> {
  return apiRequest(`/api/lab/inference-profiles/${profileId}`, inferenceProfileSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function createInferenceProfile(
  input: InferenceProfileCreate,
): Promise<InferenceProfile> {
  const payload = inferenceProfileCreateSchema.parse(input);
  return apiRequest('/api/lab/inference-profiles', inferenceProfileSchema, {
    method: 'POST',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export async function updateInferenceProfile(
  profileId: string,
  input: InferenceProfileUpdate,
): Promise<InferenceProfile> {
  const payload = inferenceProfileUpdateSchema.parse(input);
  return apiRequest(`/api/lab/inference-profiles/${profileId}`, inferenceProfileSchema, {
    method: 'PATCH',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export async function deleteInferenceProfile(profileId: string): Promise<void> {
  await apiRequestVoid(`/api/lab/inference-profiles/${profileId}`, {
    method: 'DELETE',
    headers: { Accept: 'application/json' },
  });
}
