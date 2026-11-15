import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { z } from 'zod';
import {
  CSRF_SESSION_ERROR_MESSAGE,
  SuiteApiError,
  clearCsrfToken,
  getCsrfToken,
  refreshCsrfToken,
  subscribeCsrfError,
  suiteFetch,
  suiteRequest,
  suiteRequestVoid,
} from '@/lib/suite-http';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('suite-http CSRF client', () => {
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

  it('fetches CSRF token with credentials included and stores it in memory only', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-initial-123' }));

    const token = await refreshCsrfToken();

    expect(token).toBe('csrf-initial-123');
    expect(getCsrfToken()).toBe('csrf-initial-123');
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] ?? [];
    expect(url).toBe('/api/suite/auth/csrf');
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
      .mockResolvedValueOnce(jsonResponse({ items: [], total: 0 }));

    await refreshCsrfToken();
    const res = await suiteFetch('/api/suite/roles');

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
      await suiteRequestVoid('/api/suite/roles/role-1', { method });

      const [, init] = fetchMock.mock.calls[1] ?? [];
      expect(init?.method).toBe(method);
      expect(init?.credentials).toBe('include');
      const headers = new Headers(init?.headers);
      expect(headers.get('X-CSRF-Token')).toBe('csrf-mut-1');
    },
  );

  it('refreshes CSRF token once and retries on 403 csrf_invalid', async () => {
    const roleSchema = z.object({ id: z.string(), name: z.string() });

    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'stale-token' }))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'csrf_invalid', message: 'Invalid CSRF' } }, 403),
      )
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'fresh-token' }))
      .mockResolvedValueOnce(jsonResponse({ id: 'r-1', name: 'analyst' }, 201));

    await refreshCsrfToken();

    const created = await suiteRequest('/api/suite/roles', roleSchema, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name: 'analyst', permissions: [] }),
    });

    expect(created).toEqual({ id: 'r-1', name: 'analyst' });
    expect(getCsrfToken()).toBe('fresh-token');
    expect(fetchMock).toHaveBeenCalledTimes(4);

    const firstMutationHeaders = new Headers(fetchMock.mock.calls[1]?.[1]?.headers);
    const retryMutationHeaders = new Headers(fetchMock.mock.calls[3]?.[1]?.headers);
    expect(firstMutationHeaders.get('X-CSRF-Token')).toBe('stale-token');
    expect(retryMutationHeaders.get('X-CSRF-Token')).toBe('fresh-token');
  });

  it('notifies subscribers with Italian error message when 403 csrf_invalid persists after retry', async () => {
    const listener = vi.fn();
    const unsubscribe = subscribeCsrfError(listener);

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
      suiteFetch('/api/suite/roles', {
        method: 'POST',
        body: JSON.stringify({ name: 'test', permissions: [] }),
      }),
    ).rejects.toMatchObject({
      status: 403,
      code: 'csrf_invalid',
      message: CSRF_SESSION_ERROR_MESSAGE,
    });

    expect(listener).toHaveBeenCalledTimes(1);
    expect(listener).toHaveBeenCalledWith(CSRF_SESSION_ERROR_MESSAGE);
    expect(fetchMock).toHaveBeenCalledTimes(4);

    unsubscribe();
  });

  it('does not retry CSRF on 403 permission_denied', async () => {
    const listener = vi.fn();
    const unsubscribe = subscribeCsrfError(listener);

    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'token-1' }))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'permission_denied', message: 'Forbidden' } }, 403),
      );

    await refreshCsrfToken();

    await expect(
      suiteRequestVoid('/api/suite/roles/role-1', { method: 'DELETE' }),
    ).rejects.toBeInstanceOf(SuiteApiError);

    expect(listener).not.toHaveBeenCalled();
    expect(fetchMock).toHaveBeenCalledTimes(2);

    unsubscribe();
  });

  it('parses 422 validation errors into SuiteApiError', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'token-1' }))
      .mockResolvedValueOnce(
        jsonResponse(
          {
            detail: [{ loc: ['body', 'name'], msg: 'String should have at least 2 characters' }],
          },
          422,
        ),
      );

    await refreshCsrfToken();

    try {
      await suiteRequestVoid('/api/suite/roles', { method: 'POST', body: '{}' });
      expect.unreachable('Expected SuiteApiError');
    } catch (error) {
      expect(error).toBeInstanceOf(SuiteApiError);
      if (error instanceof SuiteApiError) {
        expect(error.status).toBe(422);
        expect(error.code).toBe('validation_error');
        expect(error.validationErrors).toEqual([
          { loc: ['body', 'name'], msg: 'String should have at least 2 characters' },
        ]);
      }
    }
  });
});
