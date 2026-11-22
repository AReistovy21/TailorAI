import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { z } from 'zod';
import {
  ApiError,
  CSRF_SESSION_ERROR_MESSAGE,
  apiFetch,
  apiRequest,
  apiRequestVoid,
  clearCsrfToken,
  getCsrfToken,
  refreshCsrfToken,
} from '@/lib/http';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('http CSRF client', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    localStorage.clear();
    sessionStorage.clear();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('fetches CSRF token from /api/auth/csrf with credentials included and stores it in memory only', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-initial-123' }));

    const token = await refreshCsrfToken();

    expect(token).toBe('csrf-initial-123');
    expect(getCsrfToken()).toBe('csrf-initial-123');
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] ?? [];
    expect(url).toBe('/api/auth/csrf');
    expect(init?.method).toBe('GET');
    expect(init?.credentials).toBe('include');
  });

  it('deduplicates concurrent refreshCsrfToken calls', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-dedup-1' }));

    const [t1, t2] = await Promise.all([refreshCsrfToken(), refreshCsrfToken()]);

    expect(t1).toBe('csrf-dedup-1');
    expect(t2).toBe('csrf-dedup-1');
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('does not attach X-CSRF-Token on GET requests but sends credentials', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-1' }))
      .mockResolvedValueOnce(jsonResponse({ ok: true }));

    await refreshCsrfToken();
    const res = await apiFetch('/api/lab/hardware');

    expect(res.ok).toBe(true);
    const [, init] = fetchMock.mock.calls[1] ?? [];
    expect(init?.credentials).toBe('include');
    const headers = new Headers(init?.headers);
    expect(headers.get('X-CSRF-Token')).toBeNull();
  });

  it.each(['POST', 'PUT', 'PATCH', 'DELETE'] as const)(
    'sends X-CSRF-Token and credentials on %s requests',
    async (method) => {
      fetchMock
        .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-mut-1' }))
        .mockResolvedValueOnce(new Response(null, { status: 204 }));

      await refreshCsrfToken();
      await apiRequestVoid('/api/auth/logout', { method });

      const [, init] = fetchMock.mock.calls[1] ?? [];
      expect(init?.method).toBe(method);
      expect(init?.credentials).toBe('include');
      const headers = new Headers(init?.headers);
      expect(headers.get('X-CSRF-Token')).toBe('csrf-mut-1');
    },
  );

  it('refreshes CSRF token once and retries on 403 csrf_invalid', async () => {
    const itemSchema = z.object({ id: z.string(), name: z.string() });

    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'stale-token' }))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'csrf_invalid', message: 'Invalid CSRF' } }, 403),
      )
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'fresh-token' }))
      .mockResolvedValueOnce(jsonResponse({ id: 'r-1', name: 'ok' }, 201));

    await refreshCsrfToken();

    const created = await apiRequest('/api/lab/items', itemSchema, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name: 'ok' }),
    });

    expect(created).toEqual({ id: 'r-1', name: 'ok' });
    expect(getCsrfToken()).toBe('fresh-token');
    expect(fetchMock).toHaveBeenCalledTimes(4);

    const firstMutationHeaders = new Headers(fetchMock.mock.calls[1]?.[1]?.headers);
    const retryMutationHeaders = new Headers(fetchMock.mock.calls[3]?.[1]?.headers);
    expect(firstMutationHeaders.get('X-CSRF-Token')).toBe('stale-token');
    expect(retryMutationHeaders.get('X-CSRF-Token')).toBe('fresh-token');
  });

  it('throws ApiError when 403 csrf_invalid persists after retry', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'token-1' }))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'csrf_invalid', message: 'Invalid CSRF' } }, 403),
      )
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'token-2' }))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'csrf_invalid', message: 'Still invalid' } }, 403),
      );

    await refreshCsrfToken();

    await expect(
      apiFetch('/api/auth/logout', { method: 'POST' }),
    ).rejects.toMatchObject({
      status: 403,
      code: 'csrf_invalid',
      message: CSRF_SESSION_ERROR_MESSAGE,
    });

    expect(fetchMock).toHaveBeenCalledTimes(4);
  });

  it('parses 422 validation errors into ApiError', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'token-1' }))
      .mockResolvedValueOnce(
        jsonResponse(
          {
            detail: [{ loc: ['body', 'email'], msg: 'Invalid email' }],
          },
          422,
        ),
      );

    await refreshCsrfToken();

    try {
      await apiRequestVoid('/api/auth/login', { method: 'POST', body: '{}' });
      expect.unreachable('Expected ApiError');
    } catch (error) {
      expect(error).toBeInstanceOf(ApiError);
      if (error instanceof ApiError) {
        expect(error.status).toBe(422);
        expect(error.code).toBe('validation_error');
        expect(error.validationErrors).toEqual([
          { loc: ['body', 'email'], msg: 'Invalid email' },
        ]);
      }
    }
  });

  it('parses attemptsRemaining on 422 invalid_code DomainError into ApiError', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'token-1' }))
      .mockResolvedValueOnce(
        jsonResponse(
          {
            detail: {
              code: 'invalid_code',
              message: 'Wrong or expired code',
              attemptsRemaining: 3,
            },
          },
          422,
        ),
      );

    await refreshCsrfToken();

    try {
      await apiRequestVoid('/api/auth/verify-email', { method: 'POST', body: '{}' });
      expect.unreachable('Expected ApiError');
    } catch (error) {
      expect(error).toBeInstanceOf(ApiError);
      if (error instanceof ApiError) {
        expect(error.status).toBe(422);
        expect(error.code).toBe('invalid_code');
        expect(error.attemptsRemaining).toBe(3);
      }
    }
  });
});
