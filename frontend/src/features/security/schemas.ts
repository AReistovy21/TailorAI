import { z } from 'zod';

export const securityPolicySchema = z.object({
  airGapped: z.boolean(),
  requireAdmin2fa: z.boolean(),
  githubOauthEnabled: z.boolean(),
  ssoEnabled: z.boolean(),
});

export const totpStatusSchema = z.object({
  enabled: z.boolean(),
  required: z.boolean(),
  airGapped: z.boolean(),
});

export const totpSetupSchema = z.object({
  secret: z.string(),
  otpauthUri: z.string(),
});

export const totpCodeSchema = z.object({
  code: z
    .string()
    .trim()
    .regex(/^\d{6}$/, 'Inserisci un codice TOTP a 6 cifre.'),
});

export type SecurityPolicy = z.infer<typeof securityPolicySchema>;
export type TotpStatus = z.infer<typeof totpStatusSchema>;
export type TotpSetup = z.infer<typeof totpSetupSchema>;
export type TotpCodeInput = z.infer<typeof totpCodeSchema>;
