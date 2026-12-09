// Types and calls of contracts/N24.study.openapi.json.
import { z } from 'zod';
import { apiRequest, apiRequestVoid } from '@/lib/http';

const BASE = '/api/lab/study';
const JSON_HEADERS = { 'Content-Type': 'application/json', Accept: 'application/json' };
const GET = { method: 'GET', headers: { Accept: 'application/json' } } as const;

export const nextExamSchema = z.object({ id: z.string(), title: z.string(), date: z.string() });

export const areaSchema = z.object({
  folderId: z.string(),
  name: z.string(),
  path: z.string(),
  programFileId: z.string().nullable(),
  topicsTotal: z.number().int(),
  topicsDone: z.number().int(),
  percent: z.number().int().min(0).max(100).nullable(),
  nextExam: nextExamSchema.nullable(),
  lastStudiedAt: z.string().nullable(),
  sessions7d: z.number().int(),
});
export type Area = z.infer<typeof areaSchema>;

const areaListSchema = z.object({ items: z.array(areaSchema) });

export const programSchema = z.object({
  fileId: z.string().nullable(),
  items: z.array(z.object({ index: z.number().int(), text: z.string(), done: z.boolean() })),
  percent: z.number().int().nullable(),
  needsExtraction: z.boolean(),
});
export type Program = z.infer<typeof programSchema>;

export const eventSchema = z.object({
  id: z.string(),
  title: z.string(),
  date: z.string(),
  time: z.string().nullable(),
  areaFolderId: z.string().nullable(),
  note: z.string().nullable(),
  googleEventId: z.string().nullable(),
});
export type StudyEvent = z.infer<typeof eventSchema>;

const eventListSchema = z.object({ items: z.array(eventSchema) });

/** Mirrors EventCreate: title 1-120, note up to 500, time HH:MM or null. */
export const eventInputSchema = z.object({
  title: z.string().trim().min(1).max(120),
  date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
  time: z.string().regex(/^([01]\d|2[0-3]):[0-5]\d$/).nullable(),
  areaFolderId: z.string().nullable(),
  note: z.string().max(500).nullable(),
});
export type EventInput = z.infer<typeof eventInputSchema>;

export const sessionKindSchema = z.enum(['tutor', 'exam', 'manual']);
export type SessionKind = z.infer<typeof sessionKindSchema>;

export const sessionSchema = z.object({
  id: z.string(),
  areaFolderId: z.string(),
  areaName: z.string(),
  kind: sessionKindSchema,
  refId: z.string().nullable(),
  label: z.string().nullable(),
  startedAt: z.string(),
});
export type StudySession = z.infer<typeof sessionSchema>;

const sessionListSchema = z.object({ items: z.array(sessionSchema), total: z.number().int() });

const send = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: JSON_HEADERS,
  ...(body === undefined ? {} : { body: JSON.stringify(body) }),
});
const id = encodeURIComponent;

export const listAreas = async (): Promise<Area[]> => (await apiRequest(`${BASE}/areas`, areaListSchema, GET)).items;
export const createArea = (folderId: string) => apiRequest(`${BASE}/areas`, areaSchema, send('POST', { folderId }));
export const setAreaProgram = (folderId: string, programFileId: string | null) =>
  apiRequest(`${BASE}/areas/${id(folderId)}`, areaSchema, send('PATCH', { programFileId }));
export const removeArea = (folderId: string) => apiRequestVoid(`${BASE}/areas/${id(folderId)}`, send('DELETE'));
export const getProgram = (folderId: string) => apiRequest(`${BASE}/areas/${id(folderId)}/program`, programSchema, GET);
export const extractProgram = (folderId: string) =>
  apiRequest(`${BASE}/areas/${id(folderId)}/program/extract`, programSchema, send('POST'));
export const setProgramItem = (folderId: string, index: number, done: boolean) =>
  apiRequest(`${BASE}/areas/${id(folderId)}/program/items/${index}`, programSchema, send('PUT', { done }));

export const listEvents = async (from: string, to: string): Promise<StudyEvent[]> =>
  (await apiRequest(`${BASE}/events?from=${from}&to=${to}`, eventListSchema, GET)).items;
export const createEvent = (input: EventInput) => apiRequest(`${BASE}/events`, eventSchema, send('POST', input));
export const updateEvent = (eventId: string, input: EventInput) =>
  apiRequest(`${BASE}/events/${id(eventId)}`, eventSchema, send('PATCH', input));
export const deleteEvent = (eventId: string) => apiRequestVoid(`${BASE}/events/${id(eventId)}`, send('DELETE'));

export const listSessions = (limit = 30) => apiRequest(`${BASE}/sessions?limit=${limit}`, sessionListSchema, GET);
export const logSession = (areaFolderId: string, kind: SessionKind, label: string | null = null, refId: string | null = null) =>
  apiRequest(`${BASE}/sessions`, sessionSchema, send('POST', { areaFolderId, kind, label, ...(refId ? { refId } : {}) }));
