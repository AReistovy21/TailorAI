import { z } from 'zod';
import { it as defaultDict, type TranslationDictionary } from '@/lib/i18n/it';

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

export const promptFormatSchema = z.enum(['chat', 'raw']);

export const generationCreateSchema = z
  .object({
    engine: z.string().min(1).max(100),
    modelFile: z.string().min(1).max(400).optional(),
    modelName: z.string().min(1).max(200).optional(),
    prompt: z.string().min(1).max(8000),
    maxTokens: z.number().int().min(1).max(2048).optional(),
    context: z.number().int().min(256).max(131072).optional(),
    machineId: z.string().uuid().optional(),
    promptFormat: promptFormatSchema.optional(),
  })
  .refine(
    (val) => !(val.modelFile !== undefined && val.modelName !== undefined),
    { message: 'Specifica al massimo uno tra modelFile e modelName.' },
  );

export const generationTokenLineSchema = z.object({
  text: z.string(),
});

export const generationDoneLineSchema = z.object({
  done: z.object({
    tokens: z.number().int().min(0),
    tokensPerSecond: z.number().nullable(),
    calibrated: z.boolean(),
    warning: z.string().optional(),
  }),
});

export function createPromptFormSchema(t: TranslationDictionary) {
  return z.object({
    prompt: z
      .string()
      .trim()
      .min(1, t.chat.validation.promptRequired)
      .max(8000, t.chat.validation.promptMax),
    maxTokens: z.coerce
      .number({ invalid_type_error: t.chat.validation.maxTokensInvalid })
      .int(t.chat.validation.maxTokensInt)
      .min(1, t.chat.validation.maxTokensMin)
      .max(2048, t.chat.validation.maxTokensMax),
    context: z.coerce
      .number({ invalid_type_error: t.chat.validation.contextInvalid })
      .int(t.chat.validation.contextInt)
      .min(256, t.chat.validation.contextMin)
      .max(131072, t.chat.validation.contextMax),
    promptFormat: promptFormatSchema,
  });
}

export const promptFormSchema = createPromptFormSchema(defaultDict);

export type EngineSession = z.infer<typeof engineSessionSchema>;
export type EngineSessionList = z.infer<typeof engineSessionListSchema>;
export type SessionCreateInput = z.infer<typeof sessionCreateSchema>;
export type FitVerdict = z.infer<typeof fitVerdictSchema>;
export type FitEstimate = z.infer<typeof fitEstimateSchema>;
export type PromptFormat = z.infer<typeof promptFormatSchema>;
export type GenerationCreateInput = z.infer<typeof generationCreateSchema>;
export type GenerationMeasurement = z.infer<typeof generationDoneLineSchema>['done'];
export type PromptFormValues = z.infer<typeof promptFormSchema>;
