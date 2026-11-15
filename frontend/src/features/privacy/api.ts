import { suiteRequest, suiteRequestVoid } from '@/lib/suite-http';
import {
  type AuthLogList,
  authLogListSchema,
  type DataExportRead,
  dataExportReadSchema,
  type PurgeResult,
  purgeResultSchema,
} from './schemas';

export async function exportMyData(): Promise<DataExportRead> {
  return suiteRequest('/api/suite/privacy/me/export', dataExportReadSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function deleteMyAccount(): Promise<void> {
  await suiteRequestVoid('/api/suite/privacy/me', {
    method: 'DELETE',
  });
}

export async function listAuthLogs(limit = 25, offset = 0): Promise<AuthLogList> {
  return suiteRequest(
    `/api/suite/privacy/auth-logs?limit=${limit}&offset=${offset}`,
    authLogListSchema,
    {
      method: 'GET',
      headers: { Accept: 'application/json' },
    },
  );
}

export async function purgeAuthLogs(retentionDays = 90): Promise<PurgeResult> {
  return suiteRequest('/api/suite/privacy/auth-logs/purge', purgeResultSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({ retentionDays }),
  });
}
