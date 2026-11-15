import {
  clearCsrfToken,
  refreshCsrfToken,
  suiteRequest,
  suiteRequestVoid,
} from '@/lib/suite-http';
import { type LoginRequest, type UserRead, userReadSchema } from './schemas';

const LOGIN_ENDPOINT = '/api/suite/auth/login';
const LOGOUT_ENDPOINT = '/api/suite/auth/logout';
const ME_ENDPOINT = '/api/suite/auth/me';

/** Authenticate a Suite user and rotate the in-memory CSRF token to the new session. */
export async function login(payload: LoginRequest): Promise<UserRead> {
  const user = await suiteRequest(LOGIN_ENDPOINT, userReadSchema, {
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

/** End the current Suite session and re-initialize an anonymous CSRF token. */
export async function logout(): Promise<void> {
  await suiteRequestVoid(LOGOUT_ENDPOINT, {
    method: 'POST',
  });
  clearCsrfToken();
  await refreshCsrfToken().catch(() => undefined);
}

/** Fetch the currently signed-in Suite user with role, groups, and effective permissions. */
export async function getMe(): Promise<UserRead> {
  return suiteRequest(ME_ENDPOINT, userReadSchema, {
    method: 'GET',
    headers: {
      Accept: 'application/json',
    },
  });
}
