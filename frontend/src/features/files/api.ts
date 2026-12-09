import { z } from 'zod';
import { apiFetch, apiRequest, apiRequestVoid, parseErrorResponse } from '@/lib/http';

export const fileKindSchema = z.enum(['folder', 'md', 'pdf', 'image']);
export type FileKind = z.infer<typeof fileKindSchema>;

export const fileReadSchema = z.object({
  id: z.string(),
  parentId: z.string().nullable(),
  name: z.string(),
  relPath: z.string(),
  kind: fileKindSchema,
  size: z.number().int().nullable(),
  sha256: z.string().nullable(),
  createdAt: z.string(),
  updatedAt: z.string(),
});
export type FileRead = z.infer<typeof fileReadSchema>;

export const fileListSchema = z.object({
  items: z.array(fileReadSchema),
  total: z.number().int(),
});
export type FileList = z.infer<typeof fileListSchema>;

const contentSchema = z.object({ content: z.string() });
const textSchema = z.object({ text: z.string() });

const BASE = '/api/lab/files';
const JSON_HEADERS = { 'Content-Type': 'application/json', Accept: 'application/json' };

export function listFiles(parentId: string | null, limit = 50, offset = 0): Promise<FileList> {
  const q = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  if (parentId) q.set('parentId', parentId);
  return apiRequest(`${BASE}?${q.toString()}`, fileListSchema, { method: 'GET', headers: { Accept: 'application/json' } });
}

/** Every folder of the user, any depth, as {id, title} (area picker of the Exams dashboard); title is the path. */
export async function listFolderFiles(limit = 200): Promise<{ id: string; title: string }[]> {
  const q = new URLSearchParams({ recursive: 'true', kind: 'folder', limit: String(limit), offset: '0' });
  const page = await apiRequest(`${BASE}?${q.toString()}`, fileListSchema, { method: 'GET', headers: { Accept: 'application/json' } });
  return page.items.map((f) => ({ id: f.id, title: f.relPath })).sort((x, y) => x.title.localeCompare(y.title));
}

/** Folders, md and pdf of the user (source picker of an exam); title is the path. */
export async function listSourceFiles(limit = 200): Promise<{ id: string; title: string; isFolder: boolean }[]> {
  const pages = await Promise.all(
    ['folder', 'md', 'pdf'].map((kind) => {
      const q = new URLSearchParams({ recursive: 'true', kind, limit: String(limit), offset: '0' });
      return apiRequest(`${BASE}?${q.toString()}`, fileListSchema, { method: 'GET', headers: { Accept: 'application/json' } });
    }),
  );
  return pages.flatMap((p) => p.items).map((f) => ({ id: f.id, title: f.relPath, isFolder: f.kind === 'folder' })).sort((x, y) => x.title.localeCompare(y.title));
}

/** Every md and pdf of the user, any depth, as {id, title} pickers (Exams and Graph); title is the path. */
export async function listNoteFiles(limit = 200): Promise<{ items: { id: string; title: string }[]; total: number }> {
  const pages = await Promise.all(
    ['md', 'pdf'].map((kind) => {
      const q = new URLSearchParams({ recursive: 'true', kind, limit: String(limit), offset: '0' });
      return apiRequest(`${BASE}?${q.toString()}`, fileListSchema, { method: 'GET', headers: { Accept: 'application/json' } });
    }),
  );
  const items = pages.flatMap((p) => p.items).map((f) => ({ id: f.id, title: f.relPath }));
  items.sort((x, y) => x.title.localeCompare(y.title));
  return { items, total: items.length };
}

export function getFile(id: string): Promise<FileRead> {
  return apiRequest(`${BASE}/${id}`, fileReadSchema, { method: 'GET', headers: { Accept: 'application/json' } });
}

function post(path: string, body: unknown): Promise<FileRead> {
  return apiRequest(`${BASE}${path}`, fileReadSchema, { method: 'POST', headers: JSON_HEADERS, body: JSON.stringify(body) });
}

export const createFolder = (parentId: string | null, name: string) => post('/folders', { parentId, name });
export const createDocument = (parentId: string | null, name: string, content = '') => post('/documents', { parentId, name, content });
export const renameFile = (id: string, name: string) => post(`/${id}/rename`, { name });
export const moveFile = (id: string, parentId: string | null) => post(`/${id}/move`, { parentId });

export function deleteFile(id: string): Promise<void> {
  return apiRequestVoid(`${BASE}/${id}`, { method: 'DELETE', headers: { Accept: 'application/json' } });
}

export function uploadPdf(parentId: string | null, file: File): Promise<FileRead> {
  const form = new FormData();
  form.append('file', file);
  if (parentId) form.append('parentId', parentId);
  return apiRequest(`${BASE}/upload`, fileReadSchema, { method: 'POST', headers: { Accept: 'application/json' }, body: form });
}

export function uploadImage(parentId: string | null, file: File, name: string): Promise<FileRead> {
  const form = new FormData();
  form.append('file', file, name);
  if (parentId) form.append('parentId', parentId);
  return apiRequest(`${BASE}/images`, fileReadSchema, { method: 'POST', headers: { Accept: 'application/json' }, body: form });
}

export const inlineImageUrl = (id: string): string => `${BASE}/${id}/download?inline=1`;

export async function getContent(id: string): Promise<string> {
  return (await apiRequest(`${BASE}/${id}/content`, contentSchema, { method: 'GET', headers: { Accept: 'application/json' } })).content;
}

export async function saveContent(id: string, content: string): Promise<void> {
  await apiRequest(`${BASE}/${id}/content`, fileReadSchema, { method: 'PUT', headers: JSON_HEADERS, body: JSON.stringify({ content }) });
}

export async function getText(id: string): Promise<string> {
  return (await apiRequest(`${BASE}/${id}/text`, textSchema, { method: 'GET', headers: { Accept: 'application/json' } })).text;
}

export async function getBlob(id: string): Promise<Blob> {
  const response = await apiFetch(`${BASE}/${id}/download`, { method: 'GET' });
  if (!response.ok) throw await parseErrorResponse(response);
  return response.blob();
}

/** Downloads through fetch (cookie + errors handled by the shared client), then triggers a save. */
export async function downloadFile(entry: FileRead): Promise<void> {
  const response = await apiFetch(`${BASE}/${entry.id}/download`, { method: 'GET' });
  if (!response.ok) throw await parseErrorResponse(response);
  const url = URL.createObjectURL(await response.blob());
  const a = document.createElement('a');
  a.href = url;
  a.download = entry.name;
  a.click();
  URL.revokeObjectURL(url);
}

export const vaultInkSchema = z.enum(['ocr_done', 'no_ink', 'ocr_unavailable', 'ink_failed', 'ocr_failed']);
export const vaultResultSchema = z.object({
  folders: z.number().int(),
  notes: z.array(z.object({ path: z.string(), id: z.string(), kind: fileKindSchema, ink: vaultInkSchema })),
  skipped: z.array(z.object({ path: z.string(), reason: z.string() })),
});
export type VaultResult = z.infer<typeof vaultResultSchema>;

export function importVault(parentId: string | null, files: File[], paths: string[]): Promise<VaultResult> {
  const form = new FormData();
  files.forEach((file, i) => {
    form.append('files', file, file.name);
    form.append('paths', paths[i] ?? file.name);
  });
  if (parentId) form.append('parentId', parentId);
  return apiRequest(`${BASE}/vault-import`, vaultResultSchema, { method: 'POST', headers: { Accept: 'application/json' }, body: form });
}
