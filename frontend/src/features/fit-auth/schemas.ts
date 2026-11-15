import { z } from 'zod';

export const fitSignupSchema = z.object({
  email: z
    .string()
    .trim()
    .min(1, "Inserisci l'email.")
    .max(254, "L'email non può superare 254 caratteri.")
    .email("Inserisci un'email valida."),
  password: z
    .string()
    .min(8, 'La password deve avere almeno 8 caratteri.')
    .max(128, 'La password non può superare 128 caratteri.'),
});

export const fitLoginSchema = z.object({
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

export const fitUserReadSchema = z.object({
  id: z.string().uuid(),
  email: z.string().email(),
  createdAt: z.string(),
  updatedAt: z.string(),
});

export type FitSignupRequest = z.infer<typeof fitSignupSchema>;
export type FitLoginRequest = z.infer<typeof fitLoginSchema>;
export type FitUserRead = z.infer<typeof fitUserReadSchema>;
