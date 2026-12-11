import { z } from 'zod';
import { jobReadSchema, type JobRead } from '@/features/jobs/api';
import { apiFetch, apiRequest, apiRequestVoid, parseErrorResponse } from '@/lib/http';

export const fileKindSchema = z.enum(['folder', 'md', 'pdf', 'image']);
export type FileKind = z.infer<typeof fileKindSchema>;

export const userRefSchema = z.object({ id: z.string(), name: z.string() });
export type UserRef = z.infer<typeof userRefSchema>;

export const fileReadSchema = z.object({
  id: z.string(),
  parentId: z.string().nullable(),
  name: z.string(),
  relPath: z.string(),
  kind: fileKindSchema,
  size: z.number().int().nullable(),
  sha256: z.string().nullable(),
  tags: z.array(z.string()).default([]),
  createdAt: z.string(),
  updatedAt: z.string(),
  hidden: z.boolean().default(false),
  effectivelyHidden: z.boolean().default(false),
  createdBy: userRefSchema.nullish(),
  modifiedBy: userRefSchema.nullish(),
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

export function listFiles(parentId: string | null, limit = 50, offset = 0, tag?: string | null, images = true): Promise<FileList> {
  const q = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  if (parentId) q.set('parentId', parentId);
  if (tag) q.set('tag', tag);
  if (!images) q.set('images', 'false');
  return apiRequest(`${BASE}?${q.toString()}`, fileListSchema, { method: 'GET', headers: { Accept: 'application/json' } });
}

const PAGE = 100; // the backend caps `limit` at 100
const MAX_ITEMS = 500;

/** Every entry of one kind, any depth, read in pages of 100 (at most 500). */
export async function listAllOfKind(kind: 'folder' | 'md' | 'pdf' | 'image'): Promise<FileList['items']> {
  const items: FileList['items'] = [];
  for (let offset = 0; offset < MAX_ITEMS; offset += PAGE) {
    const q = new URLSearchParams({ recursive: 'true', visible: 'true', kind, limit: String(PAGE), offset: String(offset) });
    const page = await apiRequest(`${BASE}?${q.toString()}`, fileListSchema, { method: 'GET', headers: { Accept: 'application/json' } });
    items.push(...page.items);
    if (items.length >= page.total || page.items.length < PAGE) break;
  }
  return items;
}

const byTitle = <T extends { title: string }>(list: T[]): T[] => list.sort((x, y) => x.title.localeCompare(y.title));

/** Top-level folders of the user as {id, title} (area picker of the Exams dashboard): a subject area is a root folder. */
export async function listFolderFiles(): Promise<{ id: string; title: string }[]> {
  const items: FileList['items'] = [];
  for (let offset = 0; offset < MAX_ITEMS; offset += PAGE) {
    const page = await listFiles(null, PAGE, offset);
    items.push(...page.items);
    if (items.length >= page.total || page.items.length < PAGE) break;
  }
  return byTitle(items.filter((f) => f.kind === 'folder' && !f.effectivelyHidden).map((f) => ({ id: f.id, title: f.relPath })));
}

/** Folders, md and pdf of the user (source picker of an exam); title is the path. */
export async function listSourceFiles(): Promise<{ id: string; title: string; isFolder: boolean }[]> {
  const lists = await Promise.all((['folder', 'md', 'pdf'] as const).map(listAllOfKind));
  return byTitle(lists.flat().map((f) => ({ id: f.id, title: f.relPath, isFolder: f.kind === 'folder' })));
}

/** Every md and pdf of the user, any depth, as {id, title} pickers (Exams and Graph); title is the path. */
export async function listNoteFiles(): Promise<{ items: { id: string; title: string }[]; total: number }> {
  const lists = await Promise.all((['md', 'pdf'] as const).map(listAllOfKind));
  const items = byTitle(lists.flat().map((f) => ({ id: f.id, title: f.relPath })));
  return { items, total: items.length };
}

export function ocrPdfs(ids: string[]): Promise<JobRead> {
  return apiRequest(`${BASE}/ocr`, jobReadSchema, { method: 'POST', headers: JSON_HEADERS, body: JSON.stringify({ ids }) });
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
export const setVisibility = (id: string, hidden: boolean) =>
  apiRequest(`${BASE}/${id}/visibility`, fileReadSchema, { method: 'PATCH', headers: JSON_HEADERS, body: JSON.stringify({ hidden }) });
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

export const tagItemSchema = z.object({ tag: z.string(), count: z.number().int(), source: z.enum(['user', 'auto', 'folder']) });
export type TagItem = z.infer<typeof tagItemSchema>;
const tagListSchema = z.object({ items: z.array(tagItemSchema) });
const fileTagsSchema = z.object({ entryId: z.string(), tags: z.array(z.string()) });

export function listTags(): Promise<TagItem[]> {
  return apiRequest('/api/lab/tags', tagListSchema, { method: 'GET', headers: { Accept: 'application/json' } }).then((r) => r.items);
}

/** Replaces the user tags of a file; returns every tag of the file (stored + folder-derived). */
export function setFileTags(id: string, tags: string[]): Promise<string[]> {
  return apiRequest(`${BASE}/${id}/tags`, fileTagsSchema, { method: 'PUT', headers: JSON_HEADERS, body: JSON.stringify({ tags }) }).then((r) => r.tags);
}

export function suggestFileTags(id: string): Promise<string[]> {
  return apiRequest(`${BASE}/${id}/tags/suggest`, fileTagsSchema, { method: 'POST', headers: { Accept: 'application/json' } }).then((r) => r.tags);
}

export const permSchema = z.enum(['r', 'w', 'rw']);
export type Perm = z.infer<typeof permSchema>;

export const shareSchema = z.object({ id: z.string(), email: z.string(), name: z.string().nullable(), perm: permSchema, pending: z.boolean() });
export type Share = z.infer<typeof shareSchema>;
const shareListSchema = z.object({ items: z.array(shareSchema), total: z.number().int() });

export const sharedEntrySchema = z.object({
  id: z.string(),
  name: z.string(),
  kind: fileKindSchema,
  ownerName: z.string(),
  perm: permSchema,
  createdBy: userRefSchema,
  modifiedBy: userRefSchema,
  updatedAt: z.string(),
});
export type SharedEntry = z.infer<typeof sharedEntrySchema>;
const sharedListSchema = z.object({ items: z.array(sharedEntrySchema), total: z.number().int() });

export const listShares = (id: string): Promise<Share[]> =>
  apiRequest(`${BASE}/${id}/shares`, shareListSchema, { method: 'GET', headers: { Accept: 'application/json' } }).then((r) => r.items);

export const addShare = (id: string, email: string, perm: Perm): Promise<void> =>
  apiRequestVoid(`${BASE}/${id}/shares`, { method: 'POST', headers: JSON_HEADERS, body: JSON.stringify({ email, perm }) });

export const revokeShare = (id: string, shareId: string): Promise<void> =>
  apiRequestVoid(`${BASE}/${id}/shares/${shareId}`, { method: 'DELETE', headers: { Accept: 'application/json' } });

export const listSharedWithMe = (): Promise<SharedEntry[]> =>
  apiRequest(`${BASE}/shared-with-me`, sharedListSchema, { method: 'GET', headers: { Accept: 'application/json' } }).then((r) => r.items);

export async function getSharedContent(id: string): Promise<string> {
  return (await apiRequest(`${BASE}/shared/${id}/content`, contentSchema, { method: 'GET', headers: { Accept: 'application/json' } })).content;
}

export async function saveSharedContent(id: string, content: string): Promise<void> {
  await apiRequest(`${BASE}/shared/${id}/content`, z.object({ id: z.string() }).passthrough(), { method: 'PUT', headers: JSON_HEADERS, body: JSON.stringify({ content }) });
}
