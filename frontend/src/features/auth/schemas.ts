import { z } from 'zod';

export const loginRequestSchema = z.object({
  email: z
    .string()
    .trim()
    .min(1, "Inserisci l'email.")
    .max(254, "L'email non può superare 254 caratteri.")
    .email("Inserisci un'email valida."),
  password: z
    .string()
    .min(1, 'Inserisci la password.')
    .max(128, 'La password non può superare 128 caratteri.'),
});

export const userReadSchema = z.object({
  id: z.string().uuid(),
  email: z.string().email(),
  role: z.string(),
  groups: z.array(z.string()),
  permissions: z.array(z.string()),
  isActive: z.boolean(),
  createdAt: z.string(),
  updatedAt: z.string(),
});

export type LoginRequest = z.infer<typeof loginRequestSchema>;
export type UserRead = z.infer<typeof userReadSchema>;
