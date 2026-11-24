import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  deleteHfToken,
  forgotPassword,
  getHfTokenStatus,
  getMe,
  listAuthProviders,
  login,
  logout,
  putHfToken,
  resendCode,
  resetPassword,
  signup,
  verifyEmail,
} from '@/features/auth/api';
import { ApiError, clearCsrfToken, getCsrfToken, refreshCsrfToken } from '@/lib/http';

const USER_FIXTURE = {
  id: '11111111-1111-4111-8111-111111111111',
  email: 'user@tailorai.local',
  createdAt: '2026-11-18T12:00:00Z',
  updatedAt: '2026-11-18T12:00:00Z',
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

describe('auth api (P01.0 + P1b)', () => {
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

  it('signs up via POST /api/auth/signup returning 202 SignupPendingRead without rotating session', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ email: 'user@tailorai.local', verificationRequired: true }, 202),
    );

    const pending = await signup({ email: 'user@tailorai.local', password: 'Strong-password-1!' });

    expect(pending).toEqual({ email: 'user@tailorai.local', verificationRequired: true });
    const signupCall = fetchMock.mock.calls[1];
    expect(signupCall?.[0]).toBe('/api/auth/signup');
    expect(signupCall?.[1]?.method).toBe('POST');
    expect(signupCall?.[1]?.credentials).toBe('include');
    expect(new Headers(signupCall?.[1]?.headers).get('X-CSRF-Token')).toBe('initial-csrf');
  });

  it('verifies email via POST /api/auth/verify-email and refreshes CSRF', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(USER_FIXTURE, 200))
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'rotated-csrf' }, 200));

    const user = await verifyEmail({ email: 'user@tailorai.local', code: '482190' });

    expect(user).toEqual(USER_FIXTURE);
    expect(getCsrfToken()).toBe('rotated-csrf');
    const call = fetchMock.mock.calls[1];
    expect(call?.[0]).toBe('/api/auth/verify-email');
    expect(call?.[1]?.method).toBe('POST');
  });

  it('resends code via POST /api/auth/resend-code returning 204', async () => {
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));

    await resendCode({ email: 'user@tailorai.local' });

    const call = fetchMock.mock.calls[1];
    expect(call?.[0]).toBe('/api/auth/resend-code');
    expect(call?.[1]?.method).toBe('POST');
  });

  it('lists configured OAuth providers via GET /api/auth/providers', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ providers: ['google', 'github'] }, 200));

    const providers = await listAuthProviders();

    expect(providers).toEqual(['google', 'github']);
    expect(fetchMock.mock.calls[1]?.[0]).toBe('/api/auth/providers');
  });

  it('logs in via POST /api/auth/login with credentials and X-CSRF-Token, then refreshes CSRF', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(USER_FIXTURE, 200))
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'rotated-csrf' }, 200));

    const user = await login({ email: 'user@tailorai.local', password: 'secret-password' });

    expect(user).toEqual(USER_FIXTURE);
    expect(getCsrfToken()).toBe('rotated-csrf');
    const loginCall = fetchMock.mock.calls[1];
    expect(loginCall?.[0]).toBe('/api/auth/login');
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
      await login({ email: 'user@tailorai.local', password: 'wrong' });
      expect.fail('Expected login to reject with ApiError');
    } catch (error) {
      expect(error).toBeInstanceOf(ApiError);
      if (error instanceof ApiError) {
        expect(error.status).toBe(429);
        expect(error.code).toBe('too_many_attempts');
        expect(error.retryAfterSeconds).toBe(900);
      }
    }
  });

  it('logs out via POST /api/auth/logout, clears CSRF token and fetches a fresh anonymous CSRF token', async () => {
    fetchMock
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'anon-csrf' }, 200));

    await logout();

    expect(getCsrfToken()).toBe('anon-csrf');
    const logoutCall = fetchMock.mock.calls[1];
    expect(logoutCall?.[0]).toBe('/api/auth/logout');
    expect(logoutCall?.[1]?.method).toBe('POST');
    expect(logoutCall?.[1]?.credentials).toBe('include');
  });

  it('fetches current user from GET /api/auth/me', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(USER_FIXTURE, 200));

    const user = await getMe();

    expect(user).toEqual(USER_FIXTURE);
    const meCall = fetchMock.mock.calls[1];
    expect(meCall?.[0]).toBe('/api/auth/me');
    expect(meCall?.[1]?.credentials).toBe('include');
  });

  it('reads, saves, and deletes Hugging Face token via /api/auth/hf-token (P1c.8a)', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ isSet: false }, 200))
      .mockResolvedValueOnce(jsonResponse({ isSet: true }, 200))
      .mockResolvedValueOnce(new Response(null, { status: 204 }));

    expect(await getHfTokenStatus()).toEqual({ isSet: false });
    expect(await putHfToken({ token: 'hf_test_123' })).toEqual({ isSet: true });
    await deleteHfToken();

    const putCall = fetchMock.mock.calls[2];
    expect(putCall?.[0]).toBe('/api/auth/hf-token');
    expect(putCall?.[1]?.method).toBe('PUT');
    expect(new Headers(putCall?.[1]?.headers).get('X-CSRF-Token')).toBe('initial-csrf');

    const delCall = fetchMock.mock.calls[3];
    expect(delCall?.[0]).toBe('/api/auth/hf-token');
    expect(delCall?.[1]?.method).toBe('DELETE');
  });

  it('calls forgot-password and reset-password with CSRF and parses rememberMe in login (P1c.10a/10b)', async () => {
    fetchMock
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(jsonResponse(USER_FIXTURE, 200))
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'rotated-csrf' }, 200));

    await forgotPassword({ email: 'user@tailorai.local' });
    await resetPassword({ email: 'user@tailorai.local', code: '123456', newPassword: 'StrongPass1!' });
    await login({ email: 'user@tailorai.local', password: 'secret-password', rememberMe: true });

    const forgotCall = fetchMock.mock.calls[1];
    expect(forgotCall?.[0]).toBe('/api/auth/forgot-password');
    expect(forgotCall?.[1]?.method).toBe('POST');

    const resetCall = fetchMock.mock.calls[2];
    expect(resetCall?.[0]).toBe('/api/auth/reset-password');
    expect(resetCall?.[1]?.body).toBe(
      JSON.stringify({ email: 'user@tailorai.local', code: '123456', newPassword: 'StrongPass1!' }),
    );

    const loginCall = fetchMock.mock.calls[3];
    expect(loginCall?.[1]?.body).toBe(
      JSON.stringify({ email: 'user@tailorai.local', password: 'secret-password', rememberMe: true }),
    );
  });
});
