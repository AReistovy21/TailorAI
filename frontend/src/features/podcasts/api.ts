// Types and calls of contracts/N27.openapi.json.
import { z } from 'zod';
import { apiRequest, apiRequestVoid } from '@/lib/http';

const BASE = '/api/lab/podcasts';
const JSON_HEADERS = { 'Content-Type': 'application/json', Accept: 'application/json' };
const GET = { method: 'GET', headers: { Accept: 'application/json' } } as const;
const send = (method: string, body?: unknown) => ({
  method,
  headers: JSON_HEADERS,
  ...(body === undefined ? {} : { body: JSON.stringify(body) }),
});

const segmentSchema = z.object({ speaker: z.enum(['A', 'B']), text: z.string() });
export type Segment = z.infer<typeof segmentSchema>;
export type Style = 'lesson' | 'dialogue';
export type Length = 'short' | 'medium' | 'long';

const summarySchema = z.object({
  id: z.string(),
  title: z.string(),
  style: z.enum(['lesson', 'dialogue']),
  length: z.enum(['short', 'medium', 'long']),
  areaFolderId: z.string().nullable().optional(),
  segmentCount: z.number().int(),
  createdAt: z.string(),
});
export type PodcastSummary = z.infer<typeof summarySchema>;
const podcastSchema = summarySchema.extend({ language: z.enum(['it', 'en']), segments: z.array(segmentSchema) });
export type Podcast = z.infer<typeof podcastSchema>;
const listSchema = z.object({ items: z.array(summarySchema), total: z.number().int() });

export const listPodcasts = () => apiRequest(`${BASE}?limit=100&offset=0`, listSchema, GET);
export const getPodcast = (id: string) => apiRequest(`${BASE}/${encodeURIComponent(id)}`, podcastSchema, GET);
export const deletePodcast = (id: string) => apiRequestVoid(`${BASE}/${encodeURIComponent(id)}`, send('DELETE'));
export const generatePodcast = (input: { noteIds: string[]; style: Style; length: Length; areaFolderId?: string }) =>
  apiRequest(`${BASE}/generate`, podcastSchema, send('POST', input));

export const getVoices = () => apiRequest(`${BASE}/voices`, z.object({ cloud: z.boolean() }), GET);
export const segmentAudioUrl = (id: string, index: number) => `${BASE}/${encodeURIComponent(id)}/audio/${index}`;
