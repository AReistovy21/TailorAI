import { z } from 'zod';
import { apiKeyReadSchema } from '@/features/api-keys/schemas';
import { userReadSchema } from '@/features/auth/schemas';

export const authLogReadSchema = z.object({
  id: z.string().uuid(),
  userId: z.string().uuid().nullable(),
  email: z.string(),
  event: z.string(),
  ipAddress: z.string(),
  createdAt: z.string(),
});

export const authLogListSchema = z.object({
  items: z.array(authLogReadSchema),
  total: z.number().int().nonnegative(),
  retentionDays: z.number().int().positive(),
});

export const purgeResultSchema = z.object({
  deletedCount: z.number().int().nonnegative(),
  retentionDays: z.number().int().positive(),
});

export const dataExportReadSchema = z.object({
  exportedAt: z.string(),
  account: userReadSchema,
  apiKeys: z.array(apiKeyReadSchema),
  authLogs: z.array(authLogReadSchema),
});

export type AuthLogRead = z.infer<typeof authLogReadSchema>;
export type AuthLogList = z.infer<typeof authLogListSchema>;
export type PurgeResult = z.infer<typeof purgeResultSchema>;
export type DataExportRead = z.infer<typeof dataExportReadSchema>;
