import { z } from 'zod';

export const registeredEngineSchema = z.object({
  name: z.string(),
  version: z.string(),
  installed: z.boolean(),
  memoryOverheadBytes: z.number().int().min(0),
  weightFormats: z.array(z.string()),
  kvCacheTypes: z.array(z.string()),
  minGpuArch: z.record(z.string()),
  maxTokenProbabilities: z.number().int().min(0),
  supportsToolCalls: z.boolean(),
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

export const engineSessionSchema = z.object({
  id: z.string().uuid(),
  engineId: z.string(),
  baseUrl: z.string(),
});

export const engineSessionListSchema = z.object({
  items: z.array(engineSessionSchema),
  total: z.number().int().min(0),
});

export const sessionCreateSchema = z.object({
  engineId: z.string().min(1).max(64),
  modelFile: z.string().min(1).max(400),
  gpuLayers: z.number().int().min(0).max(999).optional(),
  contextSize: z.number().int().min(256).max(131072).optional(),
});

export const modelDownloadReadSchema = z.object({
  id: z.string().uuid(),
  modelId: z.string(),
  fileName: z.string(),
  sizeBytes: z.number().int().nullable(),
  sha256: z.string().nullable(),
  status: z.enum(['queued', 'running', 'succeeded', 'failed', 'cancelled']),
});

export const modelDownloadListSchema = z.object({
  items: z.array(modelDownloadReadSchema),
  total: z.number().int().min(0),
});

export const fitVerdictSchema = z.enum(['all_gpu', 'hybrid', 'too_big', 'unknown']);

export const fitEstimateSchema = z.object({
  verdict: fitVerdictSchema,
  estimated: z.literal(true),
  weightBytes: z.number().int().min(0).nullable(),
  kvCacheBytes: z.number().int().min(0).nullable(),
  overheadBytes: z.number().int().min(0),
  requiredBytes: z.number().int().min(0).nullable(),
  gpuLayers: z.number().int().min(0),
  totalLayers: z.number().int().min(1),
  tokensPerSecond: z.number().nullable(),
  diskOk: z.boolean().nullable(),
  context: z.number().int().min(1),
  kvBits: z.number().int(),
  reason: z.string().nullable(),
});

export const generationCreateSchema = z
  .object({
    engine: z.string().min(1).max(100),
    modelFile: z.string().min(1).max(400).optional(),
    modelName: z.string().min(1).max(200).optional(),
    prompt: z.string().min(1).max(8000),
    maxTokens: z.number().int().min(1).max(2048).optional(),
    context: z.number().int().min(256).max(131072).optional(),
    machineId: z.string().uuid().optional(),
  })
  .refine(
    (val) => (val.modelFile !== undefined) !== (val.modelName !== undefined),
    { message: 'Specifica esattamente uno tra modelFile e modelName.' },
  );

export const jobStatusSchema = z.enum(['queued', 'running', 'succeeded', 'failed', 'cancelled']);

export const jobReadSchema = z.object({
  id: z.string().uuid(),
  kind: z.string(),
  machineId: z.string().uuid(),
  status: jobStatusSchema,
  progress: z.number().int().min(0).max(100),
  message: z.string().nullable(),
  createdAt: z.string(),
});

export const jobStreamStatusEventSchema = z.object({
  status: jobStatusSchema,
  progress: z.number().int().min(0).max(100),
  message: z.string().nullable(),
});

export const jobStreamLogEventSchema = z.object({
  seq: z.number().int().min(0),
  line: z.string(),
});

export const jobStreamDoneEventSchema = z.object({
  status: z.literal('succeeded'),
  progress: z.literal(100),
  message: z.string().nullable(),
});

export const jobStreamErrorEventSchema = z.object({
  status: z.literal('failed'),
  code: z.string(),
  message: z.string(),
});

export const generationTokenLineSchema = z.object({
  text: z.string(),
});

export const generationDoneLineSchema = z.object({
  done: z.object({
    tokens: z.number().int().min(0),
    tokensPerSecond: z.number().nullable(),
    calibrated: z.boolean(),
  }),
});

export const promptFormSchema = z.object({
  prompt: z
    .string()
    .trim()
    .min(1, 'Inserisci un prompt da inviare al modello.')
    .max(8000, 'Il prompt può contenere al massimo 8.000 caratteri.'),
  maxTokens: z.coerce
    .number({ invalid_type_error: 'Inserisci un numero intero valido.' })
    .int('Inserisci un numero intero.')
    .min(1, 'Minimo 1 token.')
    .max(2048, 'Massimo 2.048 token.'),
  context: z.coerce
    .number({ invalid_type_error: 'Inserisci un numero intero valido.' })
    .int('Inserisci un numero intero.')
    .min(256, 'Contesto minimo 256 token.')
    .max(131072, 'Contesto massimo 131.072 token.'),
});

export type RegisteredEngine = z.infer<typeof registeredEngineSchema>;
export type RegisteredEngineList = z.infer<typeof registeredEngineListSchema>;
export type InstalledEngine = z.infer<typeof installedEngineSchema>;
export type InstalledEngineList = z.infer<typeof installedEngineListSchema>;
export type EngineSession = z.infer<typeof engineSessionSchema>;
export type EngineSessionList = z.infer<typeof engineSessionListSchema>;
export type SessionCreateInput = z.infer<typeof sessionCreateSchema>;
export type ModelDownloadRead = z.infer<typeof modelDownloadReadSchema>;
export type ModelDownloadList = z.infer<typeof modelDownloadListSchema>;
export type FitVerdict = z.infer<typeof fitVerdictSchema>;
export type FitEstimate = z.infer<typeof fitEstimateSchema>;
export type GenerationCreateInput = z.infer<typeof generationCreateSchema>;
export type JobStatus = z.infer<typeof jobStatusSchema>;
export type JobRead = z.infer<typeof jobReadSchema>;
export type GenerationMeasurement = z.infer<typeof generationDoneLineSchema>['done'];
export type PromptFormValues = z.infer<typeof promptFormSchema>;
