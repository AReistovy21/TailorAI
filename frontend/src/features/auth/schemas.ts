import { z } from 'zod';
import { it as defaultDict, type TranslationDictionary } from '@/lib/i18n/it';

export interface PasswordPolicyStatus {
  hasMinLength: boolean;
  hasUppercase: boolean;
  hasSpecialChar: boolean;
}

const UPPERCASE_RE = /\p{Lu}/u;
const SPECIAL_CHAR_RE = /[^\p{L}\p{N}\s]/u;

export function evaluatePasswordPolicy(password: string): PasswordPolicyStatus {
  return {
    hasMinLength: password.length >= 8,
    hasUppercase: UPPERCASE_RE.test(password),
    hasSpecialChar: SPECIAL_CHAR_RE.test(password),
  };
}

export function createSignupRequestSchema(t: TranslationDictionary) {
  return z.object({
    email: z
      .string()
      .trim()
      .min(1, t.auth.validation.emailRequired)
      .max(254, t.auth.validation.emailMax)
      .email(t.auth.validation.emailInvalid),
    password: z
      .string()
      .min(8, t.auth.validation.passwordMin)
      .max(128, t.auth.validation.passwordMax)
      .refine((val) => UPPERCASE_RE.test(val), t.auth.validation.passwordUppercase)
      .refine((val) => SPECIAL_CHAR_RE.test(val), t.auth.validation.passwordSpecial),
  });
}

export function createLoginRequestSchema(t: TranslationDictionary) {
  return z.object({
    email: z
      .string()
      .trim()
      .min(1, t.auth.validation.emailRequired)
      .max(254, t.auth.validation.emailMax)
      .email(t.auth.validation.emailInvalid),
    password: z
      .string()
      .min(1, t.auth.validation.passwordRequired)
      .max(128, t.auth.validation.passwordMax),
    rememberMe: z.boolean().default(false),
  });
}

export function createVerifyEmailRequestSchema(t: TranslationDictionary) {
  return z.object({
    email: z.string().trim().min(1).max(254).email(),
    code: z.string().regex(/^[0-9]{6}$/, t.auth.validation.codeRequired),
  });
}

export function createForgotPasswordRequestSchema(t: TranslationDictionary) {
  return z
    .object({
      email: z
        .string()
        .trim()
        .min(1, t.auth.validation.emailRequired)
        .max(254, t.auth.validation.emailMax)
        .email(t.auth.validation.emailInvalid),
    })
    .strict();
}

export function createResetPasswordRequestSchema(t: TranslationDictionary) {
  return z
    .object({
      email: z.string().trim().min(1).max(254).email(),
      code: z.string().regex(/^[0-9]{6}$/, t.auth.validation.codeRequired),
      newPassword: z
        .string()
        .min(8, t.auth.validation.passwordMin)
        .max(128, t.auth.validation.passwordMax)
        .refine((val) => UPPERCASE_RE.test(val), t.auth.validation.passwordUppercase)
        .refine((val) => SPECIAL_CHAR_RE.test(val), t.auth.validation.passwordSpecial),
    })
    .strict();
}

export function createHfTokenWriteSchema(t: TranslationDictionary) {
  return z
    .object({
      token: z
        .string()
        .min(1, t.settings.hfToken.validationRequired)
        .max(256, t.settings.hfToken.validationMax)
        .regex(/^\S+$/, t.settings.hfToken.validationNoSpaces),
    })
    .strict();
}

export const signupRequestSchema = createSignupRequestSchema(defaultDict);
export const loginRequestSchema = createLoginRequestSchema(defaultDict);
export const verifyEmailRequestSchema = createVerifyEmailRequestSchema(defaultDict);
export const forgotPasswordRequestSchema = createForgotPasswordRequestSchema(defaultDict);
export const resetPasswordRequestSchema = createResetPasswordRequestSchema(defaultDict);
export const hfTokenWriteSchema = createHfTokenWriteSchema(defaultDict);

export const hfTokenStatusSchema = z.object({
  isSet: z.boolean(),
});

export const resendCodeRequestSchema = z.object({
  email: z.string().trim().min(1).max(254).email(),
});

export const signupPendingReadSchema = z.object({
  email: z.string().email(),
  verificationRequired: z.literal(true),
});

export const authProviderSchema = z.enum(['google', 'github']);

export const authProvidersResponseSchema = z.object({
  providers: z.array(authProviderSchema),
});

export const userReadSchema = z.object({
  id: z.string().uuid(),
  email: z.string().email(),
  createdAt: z.string(),
  updatedAt: z.string(),
  isAdmin: z.boolean().default(false),
});

export type SignupRequest = z.infer<typeof signupRequestSchema>;
export type LoginRequest = z.input<typeof loginRequestSchema>;
export type VerifyEmailRequest = z.infer<typeof verifyEmailRequestSchema>;
export type ForgotPasswordRequest = z.infer<typeof forgotPasswordRequestSchema>;
export type ResetPasswordRequest = z.infer<typeof resetPasswordRequestSchema>;
export type HfTokenWrite = z.infer<typeof hfTokenWriteSchema>;
export type HfTokenStatus = z.infer<typeof hfTokenStatusSchema>;
export type ResendCodeRequest = z.infer<typeof resendCodeRequestSchema>;
export type SignupPendingRead = z.infer<typeof signupPendingReadSchema>;
export type AuthProvider = z.infer<typeof authProviderSchema>;
export type UserRead = z.infer<typeof userReadSchema>;
