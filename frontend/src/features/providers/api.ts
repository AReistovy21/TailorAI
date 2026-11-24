import { apiRequest, apiRequestVoid } from '@/lib/http';
import {
  type InstanceList,
  instanceListSchema,
  type ProviderList,
  providerListSchema,
  type ProviderRead,
  providerSchema,
  type RemoteInstanceRead,
  remoteInstanceSchema,
} from './schemas';

export async function listProviders(): Promise<ProviderList> {
  return apiRequest('/api/lab/machines/providers', providerListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function putProviderCredentials(
  providerId: string,
  credentials: Record<string, string>,
): Promise<ProviderRead> {
  return apiRequest(
    `/api/lab/machines/providers/${encodeURIComponent(providerId)}/credentials`,
    providerSchema,
    {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify({ credentials }),
    },
  );
}

export async function deleteProviderCredentials(providerId: string): Promise<void> {
  return apiRequestVoid(
    `/api/lab/machines/providers/${encodeURIComponent(providerId)}/credentials`,
    {
      method: 'DELETE',
      headers: { Accept: 'application/json' },
    },
  );
}

export async function listProviderInstances(providerId: string): Promise<InstanceList> {
  return apiRequest(
    `/api/lab/machines/providers/${encodeURIComponent(providerId)}/instances`,
    instanceListSchema,
    {
      method: 'GET',
      headers: { Accept: 'application/json' },
    },
  );
}

export async function startProviderInstance(
  providerId: string,
  instanceId: string,
): Promise<RemoteInstanceRead> {
  return apiRequest(
    `/api/lab/machines/providers/${encodeURIComponent(providerId)}/instances/${encodeURIComponent(instanceId)}/start`,
    remoteInstanceSchema,
    {
      method: 'POST',
      headers: { Accept: 'application/json' },
    },
  );
}

export async function stopProviderInstance(
  providerId: string,
  instanceId: string,
): Promise<void> {
  return apiRequestVoid(
    `/api/lab/machines/providers/${encodeURIComponent(providerId)}/instances/${encodeURIComponent(instanceId)}/stop`,
    {
      method: 'POST',
      headers: { Accept: 'application/json' },
    },
  );
}
