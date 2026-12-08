import { z } from 'zod';
import { apiRequest } from '@/lib/http';

export const aiProviderSchema = z.enum(['anthropic', 'gemini', 'claude_code']);
export type AiProvider = z.infer<typeof aiProviderSchema>;

export const AI_PROVIDERS: readonly AiProvider[] = ['anthropic', 'gemini', 'claude_code'] as const;
export const AI_KEY_PROVIDERS: readonly ('anthropic' | 'gemini')[] = ['anthropic', 'gemini'] as const;

export const AI_MODEL_SUGGESTIONS: Record<AiProvider, readonly string[]> = {
  anthropic: ['claude-sonnet-4-20250514', 'claude-3-5-haiku-20241022'],
  gemini: ['gemini-2.5-flash', 'gemini-2.5-pro'],
  claude_code: ['sonnet', 'haiku', 'opus'],
};

export const aiSettingsSchema = z.object({
  configured: z.array(aiProviderSchema),
  provider: aiProviderSchema.nullable(),
  model: z.string().nullable(),
  ocrProvider: aiProviderSchema.nullable(),
  ocrModel: z.string().nullable(),
});
export type AiSettings = z.infer<typeof aiSettingsSchema>;

export const aiKeyInputSchema = z.object({
  apiKey: z.string().trim().min(8).max(512),
});

export const aiPreferenceInputSchema = z.object({
  provider: aiProviderSchema,
  model: z
    .string()
    .trim()
    .min(1)
    .max(100)
    .regex(/^[\w.:/-]+$/),
});

export async function getAiSettings(): Promise<AiSettings> {
  return apiRequest('/api/lab/settings/ai', aiSettingsSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function putAiKey(provider: AiProvider, apiKey: string): Promise<AiSettings> {
  return apiRequest(`/api/lab/settings/ai/keys/${provider}`, aiSettingsSchema, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({ apiKey }),
  });
}

export async function deleteAiKey(provider: AiProvider): Promise<AiSettings> {
  return apiRequest(`/api/lab/settings/ai/keys/${provider}`, aiSettingsSchema, {
    method: 'DELETE',
    headers: { Accept: 'application/json' },
  });
}

export async function putAiPreference(provider: AiProvider, model: string): Promise<AiSettings> {
  return apiRequest('/api/lab/settings/ai/preference', aiSettingsSchema, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({ provider, model }),
  });
}

export async function putAiOcrPreference(provider: AiProvider, model: string): Promise<AiSettings> {
  return apiRequest('/api/lab/settings/ai/ocr', aiSettingsSchema, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({ provider, model }),
  });
}
