import { z } from 'zod';
import type { TranslationDictionary } from '@/lib/i18n/it';

export const providerSchema = z.object({
  id: z.string().min(1),
  displayName: z.string(),
  authFields: z.array(z.string()),
  supportsStopStart: z.boolean(),
  isConnected: z.boolean(),
});

export const providerListSchema = z.object({
  items: z.array(providerSchema),
  total: z.number().int().min(0),
});

export type ProviderRead = z.infer<typeof providerSchema>;
export type ProviderList = z.infer<typeof providerListSchema>;

export const remoteInstanceStatusSchema = z.enum(['running', 'stopped', 'starting', 'error']);
export type RemoteInstanceStatus = z.infer<typeof remoteInstanceStatusSchema>;

export const hostedModelSchema = z.object({
  name: z.string(),
  format: z.string().nullable(),
  engine: z.string().nullable(),
  vramGb: z.number().nullable(),
  state: z.enum(['serving', 'idle', 'loading']),
});

export const remoteInstanceSchema = z.object({
  instanceId: z.string(),
  providerId: z.string(),
  name: z.string(),
  gpuName: z.string().nullable(),
  vramGb: z.number().nullable(),
  status: remoteInstanceStatusSchema,
  hourlyCostUsd: z.number().nullable(),
  sshHost: z.string().nullable(),
  gpuCount: z.number().int().nullable(),
  ramGb: z.number().nullable(),
  vcpuCount: z.number().int().nullable(),
  diskGb: z.number().nullable(),
  diskUsedGb: z.number().nullable(),
  uptimeSeconds: z.number().int().nullable(),
  cudaVersion: z.string().nullable(),
  region: z.string().nullable(),
  networkMbps: z.number().int().nullable(),
  agentStatus: z.enum(['ready', 'busy', 'offline']),
  models: z.array(hostedModelSchema),
});

export const instanceListSchema = z.object({
  items: z.array(remoteInstanceSchema),
  total: z.number().int().min(0),
});

export type RemoteInstanceRead = z.infer<typeof remoteInstanceSchema>;
export type InstanceList = z.infer<typeof instanceListSchema>;

export function createProviderCredentialsSchema(
  authFields: string[],
  t: TranslationDictionary,
): z.ZodType<Record<string, string>> {
  const shape: Record<string, z.ZodString> = {};
  for (const field of authFields) {
    shape[field] = z
      .string()
      .min(1, t.providers.validation.required)
      .max(512, t.providers.validation.max)
      .regex(/^\S+$/, t.providers.validation.noSpaces);
  }
  return z.object(shape);
}
