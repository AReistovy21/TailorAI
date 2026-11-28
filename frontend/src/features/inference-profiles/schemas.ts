import { z } from 'zod';
import type { RegisteredEngine } from '@/features/engines/schemas';
import { it as defaultDict, type TranslationDictionary } from '@/lib/i18n/it';

export const inferenceProfileSchema = z.object({
  id: z.string().uuid(),
  name: z.string().min(1).max(100),
  engine: z.string().min(1).max(100),
  kvCacheType: z.string().max(50).nullable(),
  cudaGraphs: z.boolean(),
  contextSize: z.number().int().min(1).max(1_048_576).nullable(),
  temperature: z.number().min(0).max(2).nullable(),
  topP: z.number().min(0).max(1).nullable(),
  topK: z.number().int().min(0).max(1000).nullable(),
  createdAt: z.string(),
  updatedAt: z.string(),
});

export const inferenceProfileListSchema = z.object({
  items: z.array(inferenceProfileSchema),
  total: z.number().int().min(0),
});

export const inferenceProfileCreateSchema = z
  .object({
    name: z.string().min(1).max(100),
    engine: z.string().min(1).max(100),
    kvCacheType: z.string().max(50).nullable().optional(),
    cudaGraphs: z.boolean().optional(),
    contextSize: z.number().int().min(1).max(1_048_576).nullable().optional(),
    temperature: z.number().min(0).max(2).nullable().optional(),
    topP: z.number().min(0).max(1).nullable().optional(),
    topK: z.number().int().min(0).max(1000).nullable().optional(),
  })
  .strict();

export const inferenceProfileUpdateSchema = z
  .object({
    name: z.string().min(1).max(100).optional(),
    engine: z.string().min(1).max(100).optional(),
    kvCacheType: z.string().max(50).nullable().optional(),
    cudaGraphs: z.boolean().optional(),
    contextSize: z.number().int().min(1).max(1_048_576).nullable().optional(),
    temperature: z.number().min(0).max(2).nullable().optional(),
    topP: z.number().min(0).max(1).nullable().optional(),
    topK: z.number().int().min(0).max(1000).nullable().optional(),
  })
  .strict()
  .refine((data) => Object.keys(data).length > 0, {
    message: 'At least one field must be provided.',
  });

export type InferenceProfile = z.infer<typeof inferenceProfileSchema>;
export type InferenceProfileList = z.infer<typeof inferenceProfileListSchema>;
export type InferenceProfileCreate = z.infer<typeof inferenceProfileCreateSchema>;
export type InferenceProfileUpdate = z.infer<typeof inferenceProfileUpdateSchema>;

function optionalIntStringSchema(params: {
  min: number;
  max: number;
  intMessage: string;
  rangeMessage: string;
}) {
  return z.string().superRefine((raw, ctx) => {
    const trimmed = raw.trim();
    if (trimmed.length === 0) {
      return;
    }
    const parsed = Number(trimmed);
    if (!Number.isFinite(parsed) || !Number.isInteger(parsed)) {
      ctx.addIssue({ code: z.ZodIssueCode.custom, message: params.intMessage });
      return;
    }
    if (parsed < params.min || parsed > params.max) {
      ctx.addIssue({ code: z.ZodIssueCode.custom, message: params.rangeMessage });
    }
  });
}

function optionalNumberStringSchema(params: {
  min: number;
  max: number;
  numberMessage: string;
  rangeMessage: string;
}) {
  return z.string().superRefine((raw, ctx) => {
    const trimmed = raw.trim();
    if (trimmed.length === 0) {
      return;
    }
    const parsed = Number(trimmed);
    if (!Number.isFinite(parsed)) {
      ctx.addIssue({ code: z.ZodIssueCode.custom, message: params.numberMessage });
      return;
    }
    if (parsed < params.min || parsed > params.max) {
      ctx.addIssue({ code: z.ZodIssueCode.custom, message: params.rangeMessage });
    }
  });
}

export function createInferenceProfileFormSchema(t: TranslationDictionary) {
  const v = t.inferenceProfiles.validation;
  return z.object({
    name: z.string().trim().min(1, v.nameRequired).max(100, v.nameMax),
    engine: z.string().trim().min(1, v.engineRequired).max(100, v.engineMax),
    kvCacheType: z.string().max(50),
    cudaGraphs: z.boolean(),
    contextSize: optionalIntStringSchema({
      min: 1,
      max: 1_048_576,
      intMessage: v.contextInt,
      rangeMessage: v.contextRange,
    }),
    temperature: optionalNumberStringSchema({
      min: 0,
      max: 2,
      numberMessage: v.temperatureNumber,
      rangeMessage: v.temperatureRange,
    }),
    topP: optionalNumberStringSchema({
      min: 0,
      max: 1,
      numberMessage: v.topPNumber,
      rangeMessage: v.topPRange,
    }),
    topK: optionalIntStringSchema({
      min: 0,
      max: 1000,
      intMessage: v.topKInt,
      rangeMessage: v.topKRange,
    }),
  });
}

export const inferenceProfileFormSchema = createInferenceProfileFormSchema(defaultDict);
export type InferenceProfileFormValues = z.infer<typeof inferenceProfileFormSchema>;

export function parseOptionalInt(raw: string): number | null {
  const trimmed = raw.trim();
  if (trimmed.length === 0) {
    return null;
  }
  return Number.parseInt(trimmed, 10);
}

export function parseOptionalNumber(raw: string): number | null {
  const trimmed = raw.trim();
  if (trimmed.length === 0) {
    return null;
  }
  return Number(trimmed);
}

function normalizeRuntimeOptions(
  values: InferenceProfileFormValues,
  engineCaps: RegisteredEngine | undefined,
): { kvCacheType: string | null; cudaGraphs: boolean } {
  const rawKv = values.kvCacheType.trim();
  const kvAllowed =
    rawKv.length > 0 && (engineCaps ? engineCaps.kvCacheTypes.includes(rawKv) : true);
  const kvCacheType = kvAllowed ? rawKv : null;
  const cudaGraphs = engineCaps ? engineCaps.cudaGraphs && values.cudaGraphs : values.cudaGraphs;
  return { kvCacheType, cudaGraphs };
}

export function formValuesToCreatePayload(
  values: InferenceProfileFormValues,
  engineCaps: RegisteredEngine | undefined,
): InferenceProfileCreate {
  const { kvCacheType, cudaGraphs } = normalizeRuntimeOptions(values, engineCaps);
  return {
    name: values.name.trim(),
    engine: values.engine.trim(),
    kvCacheType,
    cudaGraphs,
    contextSize: parseOptionalInt(values.contextSize),
    temperature: parseOptionalNumber(values.temperature),
    topP: parseOptionalNumber(values.topP),
    topK: parseOptionalInt(values.topK),
  };
}

export function buildProfileUpdateDiff(
  original: InferenceProfile,
  values: InferenceProfileFormValues,
  engineCaps: RegisteredEngine | undefined,
): InferenceProfileUpdate {
  const normalized = formValuesToCreatePayload(values, engineCaps);
  const diff: InferenceProfileUpdate = {};

  if (normalized.name !== original.name) {
    diff.name = normalized.name;
  }
  if (normalized.engine !== original.engine) {
    diff.engine = normalized.engine;
  }
  if (normalized.kvCacheType !== original.kvCacheType) {
    diff.kvCacheType = normalized.kvCacheType;
  }
  if (normalized.cudaGraphs !== original.cudaGraphs) {
    diff.cudaGraphs = normalized.cudaGraphs;
  }
  if (normalized.contextSize !== original.contextSize) {
    diff.contextSize = normalized.contextSize;
  }
  if (normalized.temperature !== original.temperature) {
    diff.temperature = normalized.temperature;
  }
  if (normalized.topP !== original.topP) {
    diff.topP = normalized.topP;
  }
  if (normalized.topK !== original.topK) {
    diff.topK = normalized.topK;
  }

  return diff;
}
