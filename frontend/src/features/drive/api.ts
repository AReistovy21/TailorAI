import { z } from 'zod';
import { vaultResultSchema, type VaultResult } from '@/features/files/api';
import { apiFetch, apiRequest, parseErrorResponse } from '@/lib/http';

const BASE = '/api/lab/drive';
const JSON_HEADERS = { 'Content-Type': 'application/json', Accept: 'application/json' };

export const driveKindSchema = z.enum(['folder', 'pdf', 'image', 'markdown', 'text', 'doc', 'other']);
export type DriveKind = z.infer<typeof driveKindSchema>;

export const driveEntrySchema = z.object({
  id: z.string(),
  name: z.string(),
  kind: driveKindSchema,
  mimeType: z.string(),
  size: z.number().int().nullable(),
  modifiedTime: z.string().nullable(),
  canEdit: z.boolean(),
  webUrl: z.string().nullable(),
});
export type DriveEntry = z.infer<typeof driveEntrySchema>;

export const driveBrowsePageSchema = z.object({
  items: z.array(driveEntrySchema),
  nextPageToken: z.string().nullable(),
});
export type DriveBrowsePage = z.infer<typeof driveBrowsePageSchema>;

export const driveFileMetaSchema = z.object({
  entry: driveEntrySchema,
  path: z.array(z.object({ id: z.string(), name: z.string() })),
});
export type DriveFileMeta = z.infer<typeof driveFileMetaSchema>;

export const driveTextSchema = z.object({
  text: z.string(),
  version: z.string(),
  kind: driveKindSchema,
  canEdit: z.boolean(),
});
export type DriveText = z.infer<typeof driveTextSchema>;

export const driveSaveResultSchema = z.object({ version: z.string(), modifiedTime: z.string().nullable() });
export type DriveSaveResult = z.infer<typeof driveSaveResultSchema>;

const fileUrl = (id: string) => `${BASE}/files/${encodeURIComponent(id)}`;
const ACCEPT_JSON = { headers: { Accept: 'application/json' } };

export function browseDrive(parentId: string | null, pageToken: string | null): Promise<DriveBrowsePage> {
  const q = new URLSearchParams();
  if (parentId) q.set('parentId', parentId);
  if (pageToken) q.set('pageToken', pageToken);
  const qs = q.toString();
  return apiRequest(`${BASE}/browse${qs ? `?${qs}` : ''}`, driveBrowsePageSchema, ACCEPT_JSON);
}

export const getDriveFile = (id: string): Promise<DriveFileMeta> => apiRequest(fileUrl(id), driveFileMetaSchema, ACCEPT_JSON);

export const getDriveText = (id: string): Promise<DriveText> => apiRequest(`${fileUrl(id)}/text`, driveTextSchema, ACCEPT_JSON);

export const saveDriveText = (id: string, text: string, baseVersion: string): Promise<DriveSaveResult> =>
  apiRequest(`${fileUrl(id)}/text`, driveSaveResultSchema, {
    method: 'PUT',
    headers: JSON_HEADERS,
    body: JSON.stringify({ text, baseVersion }),
  });

/** The bytes of a pdf or an image, fetched with the session cookie so they can be shown from a blob URL. */
export async function getDriveBlob(id: string): Promise<Blob> {
  const response = await apiFetch(`${fileUrl(id)}/content`, { method: 'GET' });
  if (!response.ok) throw await parseErrorResponse(response);
  return response.blob();
}

/** Imports a Drive folder as an Obsidian vault into the Files section (parentId null = its root). */
export function importDriveVault(folderId: string, parentId: string | null): Promise<VaultResult> {
  return apiRequest(`${BASE}/vault-import`, vaultResultSchema, {
    method: 'POST',
    headers: JSON_HEADERS,
    body: JSON.stringify(parentId ? { folderId, parentId } : { folderId }),
  });
}
