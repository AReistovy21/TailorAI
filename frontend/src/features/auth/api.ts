import {
  apiRequest,
  apiRequestVoid,
  clearCsrfToken,
  refreshCsrfToken,
} from '@/lib/http';
import {
  type LoginRequest,
  type SignupRequest,
  type UserRead,
  userReadSchema,
} from './schemas';

export async function signup(payload: SignupRequest): Promise<UserRead> {
  const user = await apiRequest('/api/auth/signup', userReadSchema, {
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

export async function login(payload: LoginRequest): Promise<UserRead> {
  const user = await apiRequest('/api/auth/login', userReadSchema, {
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
