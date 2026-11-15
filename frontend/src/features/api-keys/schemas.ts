import { z } from 'zod';

export const apiKeyReadSchema = z.object({
  id: z.string().uuid(),
  name: z.string(),
  keyPrefix: z.string(),
  expiresAt: z.string().nullable(),
  revokedAt: z.string().nullable(),
  lastUsedAt: z.string().nullable(),
  createdAt: z.string(),
});

export const apiKeyCreatedSchema = apiKeyReadSchema.extend({
  rawKey: z.string(),
});

export const apiKeyListSchema = z.object({
  items: z.array(apiKeyReadSchema),
  total: z.number().int().nonnegative(),
});

export const apiKeyCreateSchema = z.object({
  name: z
    .string()
    .trim()
    .min(2, 'Il nome deve avere almeno 2 caratteri.')
    .max(100, 'Il nome non può superare 100 caratteri.'),
  expiresInDays: z
    .union([
      z.literal(''),
      z.coerce
        .number()
        .int('Inserisci un numero intero di giorni.')
        .min(1, 'Minimo 1 giorno.')
        .max(3650, 'Massimo 3650 giorni.'),
    ])
    .optional()
    .transform((val) => (val === '' || val === undefined ? undefined : val)),
});

export type ApiKeyRead = z.infer<typeof apiKeyReadSchema>;
export type ApiKeyCreated = z.infer<typeof apiKeyCreatedSchema>;
export type ApiKeyList = z.infer<typeof apiKeyListSchema>;
export type ApiKeyCreateInput = z.input<typeof apiKeyCreateSchema>;
export type ApiKeyCreate = z.infer<typeof apiKeyCreateSchema>;
