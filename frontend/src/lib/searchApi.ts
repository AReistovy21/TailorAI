import { z } from 'zod';
import { apiRequest } from './http';

export const searchItemTypeSchema = z.enum(['note', 'folder', 'file']);
export type SearchItemType = z.infer<typeof searchItemTypeSchema>;

export const searchSourceSchema = z.enum(['local', 'drive']);
export type SearchSource = z.infer<typeof searchSourceSchema>;

export const searchItemSchema = z.object({
  id: z.string(),
  name: z.string(),
  type: searchItemTypeSchema,
  source: searchSourceSchema,
  parentName: z.string().nullable(),
  webUrl: z.string().nullable(),
});
export type SearchItem = z.infer<typeof searchItemSchema>;

export const searchResponseSchema = z.object({
  items: z.array(searchItemSchema),
  driveConnected: z.boolean(),
  driveError: z.string().nullable(),
});
export type SearchResponse = z.infer<typeof searchResponseSchema>;

export interface SearchLabParams {
  q: string;
  scope?: 'all' | 'local' | 'drive';
  type?: 'all' | 'folder';
  limit?: number;
}

export async function searchLab(
  params: SearchLabParams,
  signal?: AbortSignal,
): Promise<SearchResponse> {
  const qs = new URLSearchParams();
  qs.set('q', params.q.trim());
  if (params.scope) qs.set('scope', params.scope);
  if (params.type) qs.set('type', params.type);
  if (params.limit !== undefined) qs.set('limit', String(params.limit));

  return apiRequest(`/api/lab/search?${qs.toString()}`, searchResponseSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    signal,
  });
}

/** Allow only http(s) links to drive.google.com or docs.google.com. */
export function isSafeDriveUrl(url: string | null | undefined): url is string {
  if (!url) return false;
  try {
    const parsed = new URL(url);
    return (
      (parsed.protocol === 'https:' || parsed.protocol === 'http:') &&
      (parsed.hostname === 'drive.google.com' || parsed.hostname === 'docs.google.com')
    );
  } catch {
    return false;
  }
}
