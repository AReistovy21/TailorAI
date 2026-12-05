import { apiRequest, apiRequestVoid } from '@/lib/http';
import {
  type ModelProvider,
  type ModelProviderCreatePayload,
  type ModelProviderList,
  modelProviderListSchema,
  modelProviderSchema,
  type ModelProviderUpdatePayload,
} from './schemas';

const BASE_PATH = '/api/lab/model-providers';

export async function listModelProviders(): Promise<ModelProviderList> {
  return apiRequest(BASE_PATH, modelProviderListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function createModelProvider(
  payload: ModelProviderCreatePayload,
): Promise<ModelProvider> {
  return apiRequest(BASE_PATH, modelProviderSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });
}

export async function updateModelProvider(
  providerId: string,
  payload: ModelProviderUpdatePayload,
): Promise<ModelProvider> {
  return apiRequest(`${BASE_PATH}/${encodeURIComponent(providerId)}`, modelProviderSchema, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });
}

export async function deleteModelProvider(providerId: string): Promise<void> {
  return apiRequestVoid(`${BASE_PATH}/${encodeURIComponent(providerId)}`, {
    method: 'DELETE',
    headers: { Accept: 'application/json' },
  });
}

export async function refreshModelProvider(providerId: string): Promise<ModelProvider> {
  return apiRequest(
    `${BASE_PATH}/${encodeURIComponent(providerId)}/refresh`,
    modelProviderSchema,
    {
      method: 'POST',
      headers: { Accept: 'application/json' },
    },
  );
}
