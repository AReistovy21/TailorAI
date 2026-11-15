import { suiteRequest, suiteRequestVoid } from '@/lib/suite-http';
import {
  type ApiKeyCreate,
  type ApiKeyCreated,
  apiKeyCreatedSchema,
  type ApiKeyList,
  apiKeyListSchema,
} from './schemas';

export async function listApiKeys(limit = 50, offset = 0): Promise<ApiKeyList> {
  return suiteRequest(
    `/api/suite/api-keys?limit=${limit}&offset=${offset}`,
    apiKeyListSchema,
    {
      method: 'GET',
      headers: { Accept: 'application/json' },
    },
  );
}

export async function createApiKey(payload: ApiKeyCreate): Promise<ApiKeyCreated> {
  return suiteRequest('/api/suite/api-keys', apiKeyCreatedSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });
}

export async function revokeApiKey(keyId: string): Promise<void> {
  await suiteRequestVoid(`/api/suite/api-keys/${keyId}`, {
    method: 'DELETE',
  });
}
