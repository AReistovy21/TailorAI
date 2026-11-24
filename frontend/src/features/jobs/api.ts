import { z } from 'zod';
import { apiRequest } from '@/lib/http';

// Job stream of P01.3: `status` and `log` events, then one final `done` or `error`.
// A cancelled job sends status `cancelled`, then `error` with code job_cancelled.
export const jobStatusSchema = z.enum(['queued', 'running', 'succeeded', 'failed', 'cancelled']);

export const jobStatusEventSchema = z.object({
  status: jobStatusSchema,
  progress: z.number().int().min(0).max(100),
  message: z.string().nullable(),
  bytesPerSecond: z.number().int().nullable().optional(),
  etaSeconds: z.number().int().nullable().optional(),
});

export const jobLogEventSchema = z.object({
  seq: z.number().int().min(0),
  line: z.string(),
});

export const jobDoneEventSchema = z.object({
  status: z.literal('succeeded'),
  progress: z.literal(100),
  message: z.string().nullable(),
});

export const jobErrorEventSchema = z.object({
  status: z.literal('failed'),
  code: z.string(),
  message: z.string(),
});

export const jobReadSchema = z.object({
  id: z.string().uuid(),
  kind: z.string(),
  machineId: z.string().uuid(),
  status: jobStatusSchema,
  progress: z.number().int().min(0).max(100),
  message: z.string().nullable(),
  createdAt: z.string(),
});

export type JobStatus = z.infer<typeof jobStatusSchema>;
export type JobRead = z.infer<typeof jobReadSchema>;
export type JobStatusEvent = z.infer<typeof jobStatusEventSchema>;
export type JobLogEvent = z.infer<typeof jobLogEventSchema>;
export type JobDoneEvent = z.infer<typeof jobDoneEventSchema>;
export type JobErrorEvent = z.infer<typeof jobErrorEventSchema>;

export function getJobStreamUrl(jobId: string): string {
  return `/api/lab/jobs/${encodeURIComponent(jobId)}/stream`;
}

export function openJobStream(jobId: string): EventSource {
  return new EventSource(getJobStreamUrl(jobId), { withCredentials: true });
}

export function parseJobEventPayload<T>(rawData: string, schema: z.ZodType<T>): T | null {
  try {
    const parsed: unknown = JSON.parse(rawData);
    const result = schema.safeParse(parsed);
    return result.success ? result.data : null;
  } catch {
    return null;
  }
}

export async function cancelJob(jobId: string): Promise<JobRead> {
  return apiRequest(`/api/lab/jobs/${encodeURIComponent(jobId)}/cancel`, jobReadSchema, {
    method: 'POST',
    headers: { Accept: 'application/json' },
  });
}
