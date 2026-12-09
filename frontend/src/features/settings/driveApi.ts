import { z } from 'zod';
import { apiRequest, apiRequestVoid } from '@/lib/http';

const BASE = '/api/lab/drive';
const JSON_HEADERS = { 'Content-Type': 'application/json', Accept: 'application/json' };

export const driveStatusSchema = z.object({
  configured: z.boolean(),
  connected: z.boolean(),
  accountEmail: z.string().nullable(),
  folder: z.object({ driveId: z.string(), name: z.string(), targetFolderId: z.string().nullable() }).nullable(),
  lastSyncAt: z.string().nullable(),
  canEdit: z.boolean(),
});
export type DriveStatus = z.infer<typeof driveStatusSchema>;

export const driveFolderPageSchema = z.object({
  items: z.array(z.object({ id: z.string(), name: z.string() })),
  nextPageToken: z.string().nullable(),
});
export type DriveFolderPage = z.infer<typeof driveFolderPageSchema>;

export const getDriveStatus = (): Promise<DriveStatus> =>
  apiRequest(`${BASE}/status`, driveStatusSchema, { headers: { Accept: 'application/json' } });

export const startDriveConnect = (): Promise<{ authorizationUrl: string }> =>
  apiRequest(`${BASE}/connect`, z.object({ authorizationUrl: z.string() }), { method: 'POST', headers: JSON_HEADERS });

export const disconnectDrive = (): Promise<void> => apiRequestVoid(BASE, { method: 'DELETE' });

export function listDriveFolders(parentId: string | null, pageToken?: string | null): Promise<DriveFolderPage> {
  const q = new URLSearchParams();
  if (parentId) q.set('parentId', parentId);
  if (pageToken) q.set('pageToken', pageToken);
  const qs = q.toString();
  return apiRequest(`${BASE}/folders${qs ? `?${qs}` : ''}`, driveFolderPageSchema, { headers: { Accept: 'application/json' } });
}

export const putDriveFolder = (driveId: string, name: string): Promise<DriveStatus> =>
  apiRequest(`${BASE}/folder`, driveStatusSchema, { method: 'PUT', headers: JSON_HEADERS, body: JSON.stringify({ driveId, name }) });

export const startDriveSync = (): Promise<{ jobId: string }> =>
  apiRequest(`${BASE}/sync`, z.object({ jobId: z.string() }), { method: 'POST', headers: JSON_HEADERS });

/** Only Google's own sign-in page is followed; anything else from the server is refused. */
export function isGoogleAuthUrl(url: string): boolean {
  try {
    const u = new URL(url);
    return u.protocol === 'https:' && u.hostname === 'accounts.google.com';
  } catch {
    return false;
  }
}
