import {
  apiRequest,
  apiRequestVoid,
  clearCsrfToken,
  refreshCsrfToken,
} from '@/lib/http';
import {
  type AuthProvider,
  authProvidersResponseSchema,
  type ForgotPasswordRequest,
  type HfTokenStatus,
  hfTokenStatusSchema,
  type HfTokenWrite,
  type LoginRequest,
  loginRequestSchema,
  type ResendCodeRequest,
  type ResetPasswordRequest,
  type SignupPendingRead,
  signupPendingReadSchema,
  type SignupRequest,
  type UserRead,
  userReadSchema,
  type VerifyEmailRequest,
} from './schemas';

export async function signup(payload: SignupRequest): Promise<SignupPendingRead> {
  return apiRequest('/api/auth/signup', signupPendingReadSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });
}

export async function verifyEmail(payload: VerifyEmailRequest): Promise<UserRead> {
  const user = await apiRequest('/api/auth/verify-email', userReadSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });
  await refreshCsrfToken().catch(() => undefined);
  return user;
}

export async function resendCode(payload: ResendCodeRequest): Promise<void> {
  await apiRequestVoid('/api/auth/resend-code', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  });
}

export async function listAuthProviders(): Promise<AuthProvider[]> {
  const res = await apiRequest('/api/auth/providers', authProvidersResponseSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
  return res.providers;
}

export function getOAuthStartUrl(provider: AuthProvider): string {
  return `/api/auth/oauth/${encodeURIComponent(provider)}/start`;
}

export async function login(payload: LoginRequest): Promise<UserRead> {
  const normalized = loginRequestSchema.parse(payload);
  const user = await apiRequest('/api/auth/login', userReadSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(normalized),
  });
  await refreshCsrfToken().catch(() => undefined);
  return user;
}

export async function forgotPassword(payload: ForgotPasswordRequest): Promise<void> {
  await apiRequestVoid('/api/auth/forgot-password', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  });
}

export async function resetPassword(payload: ResetPasswordRequest): Promise<void> {
  await apiRequestVoid('/api/auth/reset-password', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  });
}

export async function getHfTokenStatus(): Promise<HfTokenStatus> {
  return apiRequest('/api/auth/hf-token', hfTokenStatusSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function putHfToken(payload: HfTokenWrite): Promise<HfTokenStatus> {
  return apiRequest('/api/auth/hf-token', hfTokenStatusSchema, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });
}

export async function deleteHfToken(): Promise<void> {
  await apiRequestVoid('/api/auth/hf-token', {
    method: 'DELETE',
  });
}

export async function logout(): Promise<void> {
  await apiRequestVoid('/api/auth/logout', { method: 'POST' });
  clearCsrfToken();
  await refreshCsrfToken().catch(() => undefined);
}

export async function getMe(): Promise<UserRead> {
  return apiRequest('/api/auth/me', userReadSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}
