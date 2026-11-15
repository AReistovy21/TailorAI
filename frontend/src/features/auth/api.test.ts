import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { getMe, login, logout } from '@/features/auth/api';
import {
  clearCsrfToken,
  getCsrfToken,
  refreshCsrfToken,
  SuiteApiError,
} from '@/lib/suite-http';

const USER_FIXTURE = {
  id: '11111111-1111-4111-8111-111111111111',
  email: 'admin@quantlab.io',
  role: 'admin',
  groups: ['llm_team'],
  permissions: ['users:manage', 'roles:manage'],
  isActive: true,
  createdAt: '2026-11-15T12:00:00Z',
  updatedAt: '2026-11-15T12:00:00Z',
};

function jsonResponse(
  body: unknown,
  status = 200,
  headers: Record<string, string> = {},
): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', ...headers },
  });
}

describe('auth api', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(async () => {
    clearCsrfToken();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
    fetchMock.mockResolvedValueOnce(jsonResponse({ csrfToken: 'initial-csrf' }));
    await refreshCsrfToken();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('logs in with credentials and X-CSRF-Token, then refreshes the CSRF token', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(USER_FIXTURE, 200))
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'rotated-csrf' }, 200));

    const user = await login({ email: 'admin@quantlab.io', password: 'secret-password' });

    expect(user).toEqual(USER_FIXTURE);
    expect(getCsrfToken()).toBe('rotated-csrf');
    const loginCall = fetchMock.mock.calls[1];
    expect(loginCall?.[0]).toBe('/api/suite/auth/login');
    expect(loginCall?.[1]?.method).toBe('POST');
    expect(loginCall?.[1]?.credentials).toBe('include');
    expect(new Headers(loginCall?.[1]?.headers).get('X-CSRF-Token')).toBe('initial-csrf');
  });

  it('parses Retry-After on 429 too_many_attempts', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          detail: {
            code: 'too_many_attempts',
            message: 'Too many failed login attempts, try again later',
          },
        },
        429,
        { 'Retry-After': '900' },
      ),
    );

    try {
      await login({ email: 'admin@quantlab.io', password: 'wrong' });
      expect.fail('Expected login to reject with SuiteApiError');
    } catch (error) {
      expect(error).toBeInstanceOf(SuiteApiError);
      if (error instanceof SuiteApiError) {
        expect(error.status).toBe(429);
        expect(error.code).toBe('too_many_attempts');
        expect(error.retryAfterSeconds).toBe(900);
      }
    }
  });

  it('logs out, clears old CSRF token and fetches a fresh anonymous CSRF token', async () => {
    fetchMock
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'anon-csrf' }, 200));

    await logout();

    expect(getCsrfToken()).toBe('anon-csrf');
    const logoutCall = fetchMock.mock.calls[1];
    expect(logoutCall?.[0]).toBe('/api/suite/auth/logout');
    expect(logoutCall?.[1]?.method).toBe('POST');
    expect(logoutCall?.[1]?.credentials).toBe('include');
  });

  it('fetches current user from /api/suite/auth/me', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(USER_FIXTURE, 200));

    const user = await getMe();

    expect(user).toEqual(USER_FIXTURE);
    const meCall = fetchMock.mock.calls[1];
    expect(meCall?.[0]).toBe('/api/suite/auth/me');
    expect(meCall?.[1]?.credentials).toBe('include');
  });
});
