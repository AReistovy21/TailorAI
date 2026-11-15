import {
  clearFitCsrfToken,
  fitRequest,
  fitRequestVoid,
  refreshFitCsrfToken,
} from '@/lib/fit-http';
import {
  type FitLoginRequest,
  type FitSignupRequest,
  type FitUserRead,
  fitUserReadSchema,
} from './schemas';

export async function fitSignup(payload: FitSignupRequest): Promise<FitUserRead> {
  const user = await fitRequest('/api/fit/auth/signup', fitUserReadSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });
  await refreshFitCsrfToken().catch(() => undefined);
  return user;
}

export async function fitLogin(payload: FitLoginRequest): Promise<FitUserRead> {
  const user = await fitRequest('/api/fit/auth/login', fitUserReadSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });
  await refreshFitCsrfToken().catch(() => undefined);
  return user;
}

export async function fitLogout(): Promise<void> {
  await fitRequestVoid('/api/fit/auth/logout', { method: 'POST' });
  clearFitCsrfToken();
  await refreshFitCsrfToken().catch(() => undefined);
}

export async function fitGetMe(): Promise<FitUserRead> {
  return fitRequest('/api/fit/auth/me', fitUserReadSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}
