import { z } from 'zod';

const NAME_PATTERN = /^[a-z][a-z0-9_]*$/;

export const groupMemberReadSchema = z.object({
  id: z.string().uuid(),
  email: z.string().email(),
  role: z.string(),
  isActive: z.boolean(),
});

export const groupReadSchema = z.object({
  id: z.string().uuid(),
  name: z.string(),
  description: z.string().nullable(),
  isSystem: z.boolean(),
  memberCount: z.number().int().nonnegative(),
  createdAt: z.string(),
  updatedAt: z.string(),
});

export const groupDetailReadSchema = groupReadSchema.extend({
  members: z.array(groupMemberReadSchema),
});

export const groupListSchema = z.object({
  items: z.array(groupReadSchema),
  total: z.number().int().nonnegative(),
});

export const groupCreateSchema = z.object({
  name: z
    .string()
    .trim()
    .min(2, 'Il nome deve avere almeno 2 caratteri.')
    .max(50, 'Il nome non può superare 50 caratteri.')
    .regex(
      NAME_PATTERN,
      'Usa solo lettere minuscole, numeri e underscore (inizia con una lettera).',
    ),
  description: z
    .string()
    .trim()
    .max(255, 'La descrizione non può superare 255 caratteri.')
    .nullable()
    .optional()
    .transform((val) => (val === '' || val === undefined ? null : val)),
});

export const groupUpdateSchema = z.object({
  name: z
    .string()
    .trim()
    .min(2, 'Il nome deve avere almeno 2 caratteri.')
    .max(50, 'Il nome non può superare 50 caratteri.')
    .regex(
      NAME_PATTERN,
      'Usa solo lettere minuscole, numeri e underscore (inizia con una lettera).',
    )
    .optional(),
  description: z
    .string()
    .trim()
    .max(255, 'La descrizione non può superare 255 caratteri.')
    .nullable()
    .optional(),
});

export const groupMemberAddSchema = z.object({
  userId: z.string().uuid('Seleziona un utente valido.'),
});

export type GroupMemberRead = z.infer<typeof groupMemberReadSchema>;
export type GroupRead = z.infer<typeof groupReadSchema>;
export type GroupDetailRead = z.infer<typeof groupDetailReadSchema>;
export type GroupList = z.infer<typeof groupListSchema>;
export type GroupCreateInput = z.input<typeof groupCreateSchema>;
export type GroupCreate = z.infer<typeof groupCreateSchema>;
export type GroupUpdate = z.infer<typeof groupUpdateSchema>;
export type GroupMemberAdd = z.infer<typeof groupMemberAddSchema>;
