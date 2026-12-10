import { z } from 'zod';
import { apiRequest, apiRequestVoid } from '@/lib/http';

export const aiProviderSchema = z.enum(['anthropic', 'gemini', 'claude_code', 'agy_gemini', 'bedrock']);
export type AiProvider = z.infer<typeof aiProviderSchema>;

export const AI_PROVIDERS: readonly AiProvider[] = ['anthropic', 'gemini', 'claude_code', 'agy_gemini', 'bedrock'] as const;
export const AI_KEY_PROVIDERS: readonly ('anthropic' | 'gemini')[] = ['anthropic', 'gemini'] as const;

const CLAUDE_MODELS = ['claude-sonnet-5-5', 'claude-opus-5-5', 'claude-haiku-5-5'] as const;

export const AI_MODEL_SUGGESTIONS: Record<AiProvider, readonly string[]> = {
  anthropic: CLAUDE_MODELS,
  gemini: ['gemini-3-pro-preview', 'gemini-3-flash-preview', 'gemini-2.5-pro', 'gemini-2.5-flash'],
  claude_code: CLAUDE_MODELS,
  // From `agy models`.
  agy_gemini: [
    'gemini-4-neon-high',
    'gemini-4-neon-medium',
    'gemini-4-neon-low',
    'gemini-4-carbon-high',
    'gemini-4-carbon-medium',
    'gemini-4-hydrogen-high',
    'gemini-4-hydrogen-medium',
    'claude-opus-5-5-high',
    'claude-opus-5-5-medium',
    'claude-opus-5-5-low',
    'claude-sonnet-5-5-high',
    'claude-sonnet-5-5-medium',
    'claude-sonnet-5-5-low',
  ],
  // Qwen on Amazon Bedrock (the server's AWS role; only qwen.* ids are accepted).
  bedrock: ['qwen.qwen3-32b-v1:0', 'qwen.qwen3-235b-a22b-2507-v1:0'],
};

/** Providers that use the user's own CLI login and accept an effort level. */
export const EFFORT_PROVIDERS: readonly AiProvider[] = ['claude_code', 'agy_gemini'];

const MODEL_LABELS: Record<string, string> = {
  'claude-sonnet-5-5': 'Sonnet 5.5',
  'claude-opus-5-5': 'Opus 5.5',
  'claude-haiku-5-5': 'Haiku 5.5',
  'gemini-4-neon-high': 'Gemini 4 Neon (High)',
  'gemini-4-neon-medium': 'Gemini 4 Neon (Medium)',
  'gemini-4-neon-low': 'Gemini 4 Neon (Low)',
  'gemini-4-carbon-high': 'Gemini 4 Carbon (High)',
  'gemini-4-carbon-medium': 'Gemini 4 Carbon (Medium)',
  'gemini-4-hydrogen-high': 'Gemini 4 Hydrogen (High)',
  'gemini-4-hydrogen-medium': 'Gemini 4 Hydrogen (Medium)',
  'claude-opus-5-5-high': 'Claude Opus 5.5 (High)',
  'claude-opus-5-5-medium': 'Claude Opus 5.5 (Medium)',
  'claude-opus-5-5-low': 'Claude Opus 5.5 (Low)',
  'claude-sonnet-5-5-high': 'Claude Sonnet 5.5 (High)',
  'claude-sonnet-5-5-medium': 'Claude Sonnet 5.5 (Medium)',
  'claude-sonnet-5-5-low': 'Claude Sonnet 5.5 (Low)',
};

/** A model id that exists for the provider: the given one, else the provider's first. */
export function validModel(provider: AiProvider, model: string | null | undefined): string {
  const list = AI_MODEL_SUGGESTIONS[provider];
  return model && list.includes(model) ? model : (list[0] ?? '');
}

/** The name shown for a model id; unknown ids are shown as they are. */
export function modelLabel(id: string): string {
  return MODEL_LABELS[id] ?? id;
}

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

export const cliProviderSchema = z.enum(['claude_code', 'agy_gemini']);
export type CliProvider = z.infer<typeof cliProviderSchema>;

export const cliAccountSchema = z.object({
  provider: cliProviderSchema,
  installed: z.boolean(),
  connected: z.boolean(),
});
export type CliAccount = z.infer<typeof cliAccountSchema>;

const cliAccountListSchema = z.object({ items: z.array(cliAccountSchema) });
const cliLoginStartSchema = z.object({ loginId: z.string(), url: z.string() });
export type CliLoginStart = z.infer<typeof cliLoginStartSchema>;
const cliLoginCodeSchema = z.object({ connected: z.boolean() });

/** Only these sign-in pages are ever rendered as a link. */
export function isAllowedLoginUrl(url: string): boolean {
  return url.startsWith('https://claude.ai/') || url.startsWith('https://accounts.google.com/');
}

export const cliCodeInputSchema = z.object({
  code: z
    .string()
    .trim()
    .min(1)
    .max(2048)
    .regex(/^[\x21-\x7E]+$/), // same pattern as contracts/N34 CliLoginCode
});

export async function getCliAccounts(): Promise<CliAccount[]> {
  const res = await apiRequest('/api/lab/ai/cli-accounts', cliAccountListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
  return res.items;
}

export async function startCliLogin(provider: CliProvider): Promise<CliLoginStart> {
  return apiRequest(`/api/lab/ai/cli-accounts/${provider}/login`, cliLoginStartSchema, {
    method: 'POST',
    headers: { Accept: 'application/json' },
  });
}

export async function submitCliLoginCode(provider: CliProvider, loginId: string, code: string): Promise<boolean> {
  const res = await apiRequest(`/api/lab/ai/cli-accounts/${provider}/login/code`, cliLoginCodeSchema, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({ loginId, code }),
  });
  return res.connected;
}

export async function disconnectCliAccount(provider: CliProvider): Promise<void> {
  await apiRequestVoid(`/api/lab/ai/cli-accounts/${provider}`, { method: 'DELETE' });
}
