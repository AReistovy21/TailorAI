import { z } from 'zod';

export const registeredEngineSchema = z.object({
  name: z.string(),
  version: z.string(),
  installed: z.boolean(),
  memoryOverheadBytes: z.number().int().min(0),
  weightFormats: z.array(z.string()),
  kvCacheTypes: z.array(z.string()),
  minGpuArch: z.record(z.string(), z.string()),
  maxTokenProbabilities: z.number().int().min(0),
  supportsToolCalls: z.boolean(),
  cudaGraphs: z.boolean(),
});

export const registeredEngineListSchema = z.object({
  items: z.array(registeredEngineSchema),
  total: z.number().int().min(0),
});

export const installedEngineSchema = z.object({
  id: z.string(),
  name: z.string(),
  provider: z.enum(['github', 'uv', 'docker', 'local']),
  version: z.string(),
  supportedFormats: z.array(z.string()),
  apiStyle: z.enum(['llama_cpp', 'openai', 'custom']),
});

export const installedEngineListSchema = z.object({
  items: z.array(installedEngineSchema),
  total: z.number().int().min(0),
});

export type RegisteredEngine = z.infer<typeof registeredEngineSchema>;
export type RegisteredEngineList = z.infer<typeof registeredEngineListSchema>;
export type InstalledEngine = z.infer<typeof installedEngineSchema>;
export type InstalledEngineList = z.infer<typeof installedEngineListSchema>;
