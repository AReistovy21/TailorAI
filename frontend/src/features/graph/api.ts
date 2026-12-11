import { z } from 'zod';
import { jobReadSchema, type JobRead } from '@/features/jobs/api';
import { apiRequest, apiRequestVoid } from '@/lib/http';

export const nodeReadSchema = z.object({
  id: z.string(),
  text: z.string(),
  quote: z.string(),
  noteIds: z.array(z.string()),
  tags: z.array(z.string()).default([]),
});
export type NodeRead = z.infer<typeof nodeReadSchema>;

export const sourceReadSchema = z.object({
  noteId: z.string(),
  noteTitle: z.string(),
  quote: z.string(),
});
export type SourceRead = z.infer<typeof sourceReadSchema>;

export const chainReadSchema = z.object({
  id: z.string(),
  premiseIds: z.array(z.string()),
  conclusionId: z.string(),
  justification: z.string(),
});
export type ChainRead = z.infer<typeof chainReadSchema>;

export const graphReadSchema = z.object({
  nodes: z.array(nodeReadSchema),
  chains: z.array(chainReadSchema),
});
export type GraphRead = z.infer<typeof graphReadSchema>;

export const nodeDetailSchema = nodeReadSchema.extend({
  sources: z.array(sourceReadSchema),
  chainIds: z.array(z.string()),
});
export type NodeDetail = z.infer<typeof nodeDetailSchema>;

export async function buildGraph(noteIds: string[] | null): Promise<JobRead> {
  return apiRequest('/api/lab/graph/build', jobReadSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({ noteIds }),
  });
}

export async function getGraph(): Promise<GraphRead> {
  return apiRequest('/api/lab/graph', graphReadSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

/** Without `tag` every graph is deleted; with it, only what the notes with that tag produced. */
export async function deleteGraph(tag?: string): Promise<void> {
  return apiRequestVoid(`/api/lab/graph${tag ? `?tag=${encodeURIComponent(tag)}` : ''}`, {
    method: 'DELETE',
    headers: { Accept: 'application/json' },
  });
}

export async function getGraphNode(nodeId: string): Promise<NodeDetail> {
  return apiRequest(`/api/lab/graph/nodes/${encodeURIComponent(nodeId)}`, nodeDetailSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}
