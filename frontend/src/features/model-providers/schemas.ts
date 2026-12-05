import { z } from 'zod';
import type { TranslationDictionary } from '@/lib/i18n/it';

export const MODEL_PROVIDER_DRIVERS = [
  'openrouter',
  'openai',
  'anthropic',
  'gemini',
  'custom',
] as const;

export const modelProviderDriverSchema = z.enum(MODEL_PROVIDER_DRIVERS);
export type ModelProviderDriver = z.infer<typeof modelProviderDriverSchema>;

export const modelProviderStatusSchema = z.enum([
  'unknown',
  'not_found',
  'not_authenticated',
  'authenticated',
]);
export type ModelProviderStatus = z.infer<typeof modelProviderStatusSchema>;

export const modelProviderSchema = z.object({
  id: z.string().min(1),
  driver: modelProviderDriverSchema,
  label: z.string(),
  baseUrl: z.string(),
  enabled: z.boolean(),
  hasSecret: z.boolean(),
  models: z.array(z.string()),
  status: modelProviderStatusSchema,
  checkedAt: z.string().nullable(),
  createdAt: z.string(),
});

export type ModelProvider = z.infer<typeof modelProviderSchema>;

export const modelProviderListSchema = z.object({
  items: z.array(modelProviderSchema),
  total: z.number().int().min(0),
});

export type ModelProviderList = z.infer<typeof modelProviderListSchema>;

export interface ModelProviderCreatePayload {
  driver: ModelProviderDriver;
  label: string;
  baseUrl?: string;
  apiKey?: string;
  models?: string[];
}

export interface ModelProviderUpdatePayload {
  label?: string;
  enabled?: boolean;
  baseUrl?: string;
  apiKey?: string;
  models?: string[];
}

export interface ModelIdFieldItem {
  value: string;
}

export interface ModelProviderFormValues {
  driver: ModelProviderDriver;
  label: string;
  baseUrl: string;
  apiKey: string;
  enabled: boolean;
  models: ModelIdFieldItem[];
}

const ASCII_NO_SPACES_RE = /^[\x21-\x7E]+$/;

function validateOptionalApiKey(
  apiKey: string,
  ctx: z.RefinementCtx,
  t: TranslationDictionary,
): void {
  if (apiKey.length === 0) {
    return;
  }
  if (apiKey.length > 500) {
    ctx.addIssue({
      code: z.ZodIssueCode.custom,
      path: ['apiKey'],
      message: t.settings.modelProviders.validation.apiKeyMax,
    });
  } else if (!ASCII_NO_SPACES_RE.test(apiKey)) {
    ctx.addIssue({
      code: z.ZodIssueCode.custom,
      path: ['apiKey'],
      message: t.settings.modelProviders.validation.apiKeyAsciiNoSpaces,
    });
  }
}

function validateModelsArray(
  models: ModelIdFieldItem[],
  ctx: z.RefinementCtx,
  t: TranslationDictionary,
): void {
  if (models.length > 50) {
    ctx.addIssue({
      code: z.ZodIssueCode.custom,
      path: ['models'],
      message: t.settings.modelProviders.validation.modelsMax,
    });
  }
  models.forEach((item, index) => {
    const trimmed = item.value.trim();
    if (trimmed.length === 0) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ['models', index, 'value'],
        message: t.settings.modelProviders.validation.modelIdRequired,
      });
    } else if (trimmed.length > 200) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ['models', index, 'value'],
        message: t.settings.modelProviders.validation.modelIdMax,
      });
    }
  });
}

export function createModelProviderFormSchema(
  mode: 'create' | 'edit',
  fixedDriver: ModelProviderDriver | null,
  t: TranslationDictionary,
): z.ZodType<ModelProviderFormValues> {
  return z
    .object({
      driver: modelProviderDriverSchema,
      label: z
        .string()
        .trim()
        .min(1, t.settings.modelProviders.validation.labelRequired)
        .max(100, t.settings.modelProviders.validation.labelMax),
      baseUrl: z.string(),
      apiKey: z.string(),
      enabled: z.boolean(),
      models: z.array(z.object({ value: z.string() })),
    })
    .superRefine((values, ctx) => {
      const effectiveDriver = mode === 'edit' && fixedDriver ? fixedDriver : values.driver;
      if (effectiveDriver === 'custom' && values.baseUrl.trim().length === 0) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['baseUrl'],
          message: t.settings.modelProviders.validation.baseUrlRequired,
        });
      }
      validateOptionalApiKey(values.apiKey, ctx, t);
      validateModelsArray(values.models, ctx, t);
    });
}
