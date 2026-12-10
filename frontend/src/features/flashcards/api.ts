// Types and calls of contracts/N26.openapi.json.
import { z } from 'zod';
import { apiRequest, apiRequestVoid } from '@/lib/http';

const BASE = '/api/lab/flashcards';
const JSON_HEADERS = { 'Content-Type': 'application/json', Accept: 'application/json' };
const GET = { method: 'GET', headers: { Accept: 'application/json' } } as const;
const send = (method: string, body?: unknown) => ({
  method,
  headers: JSON_HEADERS,
  ...(body === undefined ? {} : { body: JSON.stringify(body) }),
});
const id = encodeURIComponent;

export const gradeSchema = z.enum(['again', 'hard', 'good', 'easy']);
export type Grade = z.infer<typeof gradeSchema>;

export const flashcardSchema = z.object({
  id: z.string(),
  front: z.string(),
  back: z.string(),
  areaFolderId: z.string().nullable().optional(),
  sourceFileId: z.string().nullable().optional(),
  dueAt: z.string(),
  intervalDays: z.number().int(),
  ease: z.number(),
  reps: z.number().int(),
});
export type Flashcard = z.infer<typeof flashcardSchema>;

const listSchema = z.object({ items: z.array(flashcardSchema), total: z.number().int() });
const summarySchema = z.object({
  items: z.array(z.object({ areaFolderId: z.string().nullable().optional(), total: z.number().int(), due: z.number().int() })),
});
const generateSchema = z.object({ created: z.number().int(), items: z.array(flashcardSchema) });

export const getSummary = async () =>
  (await apiRequest(`${BASE}/summary`, summarySchema, GET)).items.map((d) => ({ ...d, areaFolderId: d.areaFolderId ?? null }));

/** `area`: undefined = every deck, null = cards without area (not filterable by the API, so the caller filters). */
export function listCards(opts: { areaFolderId?: string; due?: boolean; limit?: number; offset?: number } = {}) {
  const q = new URLSearchParams({ limit: String(opts.limit ?? 100), offset: String(opts.offset ?? 0) });
  if (opts.areaFolderId) q.set('areaFolderId', opts.areaFolderId);
  if (opts.due) q.set('due', 'true');
  return apiRequest(`${BASE}?${q.toString()}`, listSchema, GET);
}
export const createCard = (input: { front: string; back: string; areaFolderId?: string | null }) =>
  apiRequest(BASE, flashcardSchema, send('POST', input));
export const updateCard = (cardId: string, input: { front?: string; back?: string }) =>
  apiRequest(`${BASE}/${id(cardId)}`, flashcardSchema, send('PATCH', input));
export const deleteCard = (cardId: string) => apiRequestVoid(`${BASE}/${id(cardId)}`, send('DELETE'));
export const deleteDeck = (areaFolderId: string | null) =>
  apiRequestVoid(`${BASE}/deck?areaFolderId=${areaFolderId ? id(areaFolderId) : 'none'}`, send('DELETE'));
export const reviewCard = (cardId: string, grade: Grade) =>
  apiRequest(`${BASE}/${id(cardId)}/review`, flashcardSchema, send('POST', { grade }));
export const generateCards = (input: { noteIds: string[]; count: number; areaFolderId?: string }) =>
  apiRequest(`${BASE}/generate`, generateSchema, send('POST', input));
