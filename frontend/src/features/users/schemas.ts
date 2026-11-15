import { z } from 'zod';
import { userReadSchema } from '@/features/auth/schemas';

const NAME_PATTERN = /^[a-z][a-z0-9_]*$/;

export const userCreateSchema = z.object({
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
  role: z
    .string()
    .trim()
    .min(2, 'Inserisci un ruolo valido.')
    .max(50)
    .regex(NAME_PATTERN, 'Usa solo lettere minuscole, numeri e underscore.'),
  groups: z
    .array(
      z
        .string()
        .trim()
        .min(2)
        .max(50)
        .regex(NAME_PATTERN, 'Gruppo non valido.'),
    )
    .default([]),
  isActive: z.boolean().default(true),
});

export const userUpdateSchema = z.object({
  role: z
    .string()
    .trim()
    .min(2)
    .max(50)
    .regex(NAME_PATTERN, 'Usa solo lettere minuscole, numeri e underscore.')
    .optional(),
  groups: z.array(z.string().trim().min(2).max(50).regex(NAME_PATTERN)).optional(),
  isActive: z.boolean().optional(),
});

export const userListSchema = z.object({
  items: z.array(userReadSchema),
  total: z.number().int().nonnegative(),
});

export type UserCreateInput = z.input<typeof userCreateSchema>;
export type UserCreate = z.infer<typeof userCreateSchema>;
export type UserUpdate = z.infer<typeof userUpdateSchema>;
export type UserList = z.infer<typeof userListSchema>;
