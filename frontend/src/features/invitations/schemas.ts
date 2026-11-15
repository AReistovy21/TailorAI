import { z } from 'zod';

const NAME_PATTERN = /^[a-z][a-z0-9_]*$/;

export const invitationStatusSchema = z.enum([
  'pending',
  'accepted',
  'revoked',
  'expired',
]);

export const invitationCreateSchema = z.object({
  email: z
    .string()
    .trim()
    .min(1, "Inserisci l'email.")
    .max(254, "L'email non può superare 254 caratteri.")
    .email("Inserisci un'email valida."),
  role: z.string().trim().min(2).max(50).regex(NAME_PATTERN),
  groups: z.array(z.string().trim().min(2).max(50).regex(NAME_PATTERN)).default([]),
});

export const invitationReadSchema = z.object({
  id: z.string().uuid(),
  email: z.string().email(),
  role: z.string(),
  groups: z.array(z.string()),
  status: invitationStatusSchema,
  expiresAt: z.string(),
  createdAt: z.string(),
});

export const invitationCreatedSchema = invitationReadSchema.extend({
  inviteUrl: z.string(),
  emailSent: z.boolean(),
});

export const invitationListSchema = z.object({
  items: z.array(invitationReadSchema),
  total: z.number().int().nonnegative(),
});

export const invitationVerifySchema = z.object({
  email: z.string().email(),
  role: z.string(),
  expiresAt: z.string(),
});

export const invitationAcceptSchema = z
  .object({
    password: z
      .string()
      .min(8, 'La password deve avere almeno 8 caratteri.')
      .max(128, 'La password non può superare 128 caratteri.'),
    confirmPassword: z.string().min(1, 'Conferma la password.'),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: 'Le password non coincidono.',
    path: ['confirmPassword'],
  });

export const invitationAcceptedSchema = z.object({
  email: z.string().email(),
});

export type InvitationRead = z.infer<typeof invitationReadSchema>;
export type InvitationCreated = z.infer<typeof invitationCreatedSchema>;
export type InvitationCreate = z.infer<typeof invitationCreateSchema>;
export type InvitationVerify = z.infer<typeof invitationVerifySchema>;
export type InvitationAcceptForm = z.infer<typeof invitationAcceptSchema>;
