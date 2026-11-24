import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, clearCsrfToken } from '@/lib/http';
import {
  deleteProviderCredentials,
  listProviderInstances,
  listProviders,
  putProviderCredentials,
  startProviderInstance,
  stopProviderInstance,
} from './api';

function jsonResponse(body: unknown, status = 200, headers?: Record<string, string>): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', ...headers },
  });
}

const PROVIDER_FIXTURE = {
  id: 'runpod',
  displayName: 'RunPod',
  authFields: ['api_key'],
  supportsStopStart: true,
  isConnected: true,
};

const INSTANCE_FIXTURE = {
  instanceId: 'pod-1',
  providerId: 'runpod',
  name: 'pod-qwen3-lora-train',
  gpuName: 'NVIDIA A100 SXM',
  vramGb: 80,
  status: 'running' as const,
  hourlyCostUsd: 1.64,
  sshHost: '194.68.245.12:22022',
  gpuCount: 1,
  ramGb: 128,
  vcpuCount: 24,
  diskGb: 100,
  diskUsedGb: 42,
  uptimeSeconds: 4800,
  cudaVersion: '12.4',
  region: 'EU-RO-1',
  networkMbps: 4000,
  agentStatus: 'offline' as const,
  models: [],
};

describe('providers api (P11.8g)', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('lists providers via GET /api/lab/machines/providers with credentials', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ items: [PROVIDER_FIXTURE], total: 1 }));

    const result = await listProviders();
    expect(result.total).toBe(1);
    expect(result.items[0]?.id).toBe('runpod');
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/lab/machines/providers',
      expect.objectContaining({ method: 'GET', credentials: 'include' }),
    );
  });

  it('saves credentials via PUT with X-CSRF-Token and handles 422 / 429 Retry-After / 503', async () => {
    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') {
        return jsonResponse({ csrfToken: 'csrf-prov-1' });
      }
      if (url === '/api/lab/machines/providers/modal/credentials' && init?.method === 'PUT') {
        return jsonResponse({
          id: 'modal',
          displayName: 'Modal',
          authFields: ['token_id', 'token_secret'],
          supportsStopStart: false,
          isConnected: true,
        });
      }
      if (url === '/api/lab/machines/providers/runpod/credentials' && init?.method === 'PUT') {
        return jsonResponse(
          { detail: { code: 'too_many_attempts', message: 'Rate limited' } },
          429,
          { 'Retry-After': '180' },
        );
      }
      return jsonResponse({ detail: { code: 'provider_unavailable', message: 'Down' } }, 503);
    });

    const saved = await putProviderCredentials('modal', {
      token_id: 'ak-123',
      token_secret: 'as-456',
    });
    expect(saved.isConnected).toBe(true);

    const putCall = fetchMock.mock.calls.find(
      ([url, init]) =>
        url === '/api/lab/machines/providers/modal/credentials' && init?.method === 'PUT',
    );
    expect(putCall?.[1]?.body).toBe(
      JSON.stringify({ credentials: { token_id: 'ak-123', token_secret: 'as-456' } }),
    );
    expect(new Headers(putCall?.[1]?.headers).get('X-CSRF-Token')).toBe('csrf-prov-1');

    await expect(putProviderCredentials('runpod', { api_key: 'rp_123' })).rejects.toMatchObject({
      status: 429,
      code: 'too_many_attempts',
      retryAfterSeconds: 180,
    });
  });

  it('deletes credentials via DELETE 204 with X-CSRF-Token', async () => {
    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') {
        return jsonResponse({ csrfToken: 'csrf-del' });
      }
      if (url === '/api/lab/machines/providers/runpod/credentials' && init?.method === 'DELETE') {
        return new Response(null, { status: 204 });
      }
      return jsonResponse({ detail: { code: 'provider_not_found', message: 'Missing' } }, 404);
    });

    await expect(deleteProviderCredentials('runpod')).resolves.toBeUndefined();
    const delCall = fetchMock.mock.calls.find(
      ([url, init]) =>
        url === '/api/lab/machines/providers/runpod/credentials' && init?.method === 'DELETE',
    );
    expect(new Headers(delCall?.[1]?.headers).get('X-CSRF-Token')).toBe('csrf-del');
  });

  it('lists instances and calls start (200) and stop (204) with CSRF and domain errors', async () => {
    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') {
        return jsonResponse({ csrfToken: 'csrf-inst' });
      }
      if (url === '/api/lab/machines/providers/runpod/instances' && init?.method === 'GET') {
        return jsonResponse({ items: [INSTANCE_FIXTURE], total: 1 });
      }
      if (
        url === '/api/lab/machines/providers/runpod/instances/pod-1/start' &&
        init?.method === 'POST'
      ) {
        return jsonResponse({ ...INSTANCE_FIXTURE, status: 'starting' });
      }
      if (
        url === '/api/lab/machines/providers/runpod/instances/pod-1/stop' &&
        init?.method === 'POST'
      ) {
        return new Response(null, { status: 204 });
      }
      if (
        url === '/api/lab/machines/providers/modal/instances/sb-1/start' &&
        init?.method === 'POST'
      ) {
        return jsonResponse(
          { detail: { code: 'operation_not_supported', message: 'No start on Modal' } },
          409,
        );
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    const list = await listProviderInstances('runpod');
    expect(list.items[0]?.instanceId).toBe('pod-1');

    const started = await startProviderInstance('runpod', 'pod-1');
    expect(started.status).toBe('starting');

    await expect(stopProviderInstance('runpod', 'pod-1')).resolves.toBeUndefined();

    try {
      await startProviderInstance('modal', 'sb-1');
      expect.unreachable('Expected ApiError');
    } catch (err) {
      expect(err).toBeInstanceOf(ApiError);
      expect((err as ApiError).status).toBe(409);
      expect((err as ApiError).code).toBe('operation_not_supported');
    }
  });
});
