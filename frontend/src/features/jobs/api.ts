import { z } from 'zod';

export const jobStatusSchema = z.enum(['queued', 'running', 'succeeded', 'failed']);

export const jobStatusEventSchema = z.object({
  status: jobStatusSchema,
  progress: z.number().int().min(0).max(100),
  message: z.string().nullable(),
});

export const jobDoneEventSchema = z.object({
  status: z.literal('succeeded'),
  progress: z.literal(100),
  message: z.string().nullable(),
});

export const jobErrorEventSchema = z.object({
  status: z.literal('failed'),
  code: z.string().regex(/^[a-z][a-z0-9_]*$/),
  message: z.string(),
});

export type JobStatus = z.infer<typeof jobStatusSchema>;
export type JobStatusEvent = z.infer<typeof jobStatusEventSchema>;
export type JobDoneEvent = z.infer<typeof jobDoneEventSchema>;
export type JobErrorEvent = z.infer<typeof jobErrorEventSchema>;

// Empty in development (Vite proxies /api); the Suite API origin when served elsewhere,
// which must equal the backend's ALLOWED_ORIGIN counterpart for credentialed CORS.
const API_BASE_URL: string = import.meta.env.VITE_API_BASE_URL ?? '';

export function getJobStreamUrl(jobId: string): string {
  return `${API_BASE_URL}/api/suite/jobs/${encodeURIComponent(jobId)}/stream`;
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
