import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, clearCsrfToken } from '@/lib/http';
import {
  listArtifacts,
  listQuantizationOptions,
  listQuantizations,
  startQuantization,
} from './api';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('quantization api (P2.9)', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('fetches quantization options with engine and optional gpuArch', async () => {
    const optionsBody = {
      items: [
        {
          method: 'gguf',
          label: 'GGUF',
          output: 'file',
          format: 'Q4_K_M',
          enabled: true,
          blockedReason: null,
          calibration: 'none',
          typicalSeconds: 120,
        },
        {
          method: 'awq',
          label: 'AWQ',
          output: 'folder',
          format: 'INT4',
          enabled: false,
          blockedReason: 'Requires CUDA compute capability 8.0 or newer.',
          calibration: 'required',
          typicalSeconds: 480,
        },
      ],
    };

    fetchMock.mockResolvedValueOnce(jsonResponse(optionsBody, 200));

    const result = await listQuantizationOptions({ engine: 'llama.cpp', gpuArch: '7.5' });

    expect(result).toEqual(optionsBody);
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/lab/quantizations/options?engine=llama.cpp&gpuArch=7.5',
      expect.objectContaining({ method: 'GET', credentials: 'include' }),
    );
  });

  it('parses label and output from quantization options and rejects missing or invalid output (P2.7d)', async () => {
    const optionsBody = {
      items: [
        {
          method: 'fp8',
          label: 'FP8',
          output: 'folder',
          format: 'fp8',
          enabled: true,
          blockedReason: null,
          calibration: 'none',
          typicalSeconds: 120,
        },
      ],
    };

    fetchMock
      .mockResolvedValueOnce(jsonResponse(optionsBody, 200))
      .mockResolvedValueOnce(
        jsonResponse(
          {
            items: [
              {
                method: 'fp8',
                label: 'FP8',
                output: 'archive',
                format: 'fp8',
                enabled: true,
                blockedReason: null,
                calibration: 'none',
                typicalSeconds: 120,
              },
            ],
          },
          200,
        ),
      )
      .mockResolvedValueOnce(
        jsonResponse(
          {
            items: [
              {
                method: 'fp8',
                output: 'folder',
                format: 'fp8',
                enabled: true,
                blockedReason: null,
                calibration: 'none',
                typicalSeconds: 120,
              },
            ],
          },
          200,
        ),
      );

    const parsed = await listQuantizationOptions({ engine: 'vllm', gpuArch: '8.9' });
    expect(parsed.items[0]).toMatchObject({
      method: 'fp8',
      label: 'FP8',
      output: 'folder',
    });

    await expect(listQuantizationOptions({ engine: 'vllm' })).rejects.toThrow();
    await expect(listQuantizationOptions({ engine: 'vllm' })).rejects.toThrow();
  });

  it('throws ApiError with code on 404 from options endpoint', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ detail: { code: 'engine_not_found', message: 'Engine missing' } }, 404),
    );

    await expect(listQuantizationOptions({ engine: 'unknown' })).rejects.toMatchObject({
      status: 404,
      code: 'engine_not_found',
      message: 'Engine missing',
    });
  });

  it('starts quantization with CSRF token and returns 202 Job', async () => {
    const jobFixture = {
      id: '55555555-5555-4555-8555-555555555555',
      kind: 'quantization',
      machineId: '00000000-0000-0000-0000-000000000001',
      status: 'queued',
      progress: 0,
      message: null,
      createdAt: '2026-11-26T12:00:00Z',
    };

    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-quant-1' }, 200))
      .mockResolvedValueOnce(jsonResponse(jobFixture, 202));

    const result = await startQuantization({
      sourceModel: 'meta-llama/Llama-3.2-1B',
      method: 'gguf',
      format: 'Q4_K_M',
      engine: 'llama.cpp',
      calibrationDataset: 'wikitext-2',
      gpuArch: '8.6',
    });

    expect(result).toEqual(jobFixture);
    const postCall = fetchMock.mock.calls[1]!;
    expect(postCall[0]).toBe('/api/lab/quantizations');
    const init = postCall[1]!;
    expect(init.method).toBe('POST');
    expect(init.credentials).toBe('include');
    const headers = new Headers(init.headers);
    expect(headers.get('X-CSRF-Token')).toBe('csrf-quant-1');
    expect(JSON.parse(init.body as string)).toEqual({
      sourceModel: 'meta-llama/Llama-3.2-1B',
      method: 'gguf',
      format: 'Q4_K_M',
      engine: 'llama.cpp',
      calibrationDataset: 'wikitext-2',
      gpuArch: '8.6',
    });
  });

  it('surfaces 422 recipe_invalid code and reasons message from startQuantization', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-quant-1' }, 200))
      .mockResolvedValueOnce(
        jsonResponse(
          {
            detail: {
              code: 'recipe_invalid',
              message: 'Engine does not support AWQ; Calibration dataset is required.',
            },
          },
          422,
        ),
      );

    let caught: unknown;
    try {
      await startQuantization({
        sourceModel: 'meta-llama/Llama-3.2-1B',
        method: 'awq',
        format: 'INT4',
        engine: 'llama.cpp',
      });
    } catch (error) {
      caught = error;
    }

    expect(caught).toBeInstanceOf(ApiError);
    expect(caught).toMatchObject({
      status: 422,
      code: 'recipe_invalid',
      message: 'Engine does not support AWQ; Calibration dataset is required.',
    });
  });

  it('lists artifacts with limit and offset paging and surfaces 503 lab_database_unavailable', async () => {
    const pageFixture = {
      items: [
        {
          id: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
          sourceModel: 'meta-llama/Llama-3.2-1B',
          method: 'gguf',
          format: 'Q4_K_M',
          recipeHash: 'a1b2c3d4e5f678901234567890abcdef',
          sizeBytes: 750000000,
          sha256: 'f'.repeat(64),
          isFolder: false,
          createdAt: '2026-11-26T12:15:00Z',
        },
      ],
      total: 1,
    };

    fetchMock
      .mockResolvedValueOnce(jsonResponse(pageFixture, 200))
      .mockResolvedValueOnce(
        jsonResponse(
          { detail: { code: 'lab_database_unavailable', message: 'Lab DB unavailable' } },
          503,
        ),
      );

    const page = await listArtifacts(20, 40);
    expect(page).toEqual(pageFixture);
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/lab/artifacts?limit=20&offset=40',
      expect.objectContaining({ method: 'GET', credentials: 'include' }),
    );

    await expect(listArtifacts(20, 0)).rejects.toMatchObject({
      status: 503,
      code: 'lab_database_unavailable',
    });
  });

  it('parses isFolder on artifacts and rejects payloads missing isFolder (P2.7d)', async () => {
    const folderFixture = {
      items: [
        {
          id: 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
          sourceModel: 'Qwen/Qwen3-0.6B',
          method: 'fp8',
          format: 'fp8',
          recipeHash: '11223344556677889900aabbccddeeff',
          sizeBytes: 641728512,
          sha256: '4e8a'.padEnd(64, '0'),
          isFolder: true,
          createdAt: '2026-11-28T09:00:00Z',
        },
      ],
      total: 1,
    };

    fetchMock
      .mockResolvedValueOnce(jsonResponse(folderFixture, 200))
      .mockResolvedValueOnce(
        jsonResponse(
          {
            items: [
              {
                id: 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
                sourceModel: 'Qwen/Qwen3-0.6B',
                method: 'gguf',
                format: 'Q8_0',
                recipeHash: '11223344556677889900aabbccddeeff',
                sizeBytes: 640000000,
                sha256: '9f2c'.padEnd(64, '0'),
                createdAt: '2026-11-28T09:00:00Z',
              },
            ],
            total: 1,
          },
          200,
        ),
      );

    const parsed = await listArtifacts(20, 0);
    expect(parsed.items[0]?.isFolder).toBe(true);

    await expect(listArtifacts(20, 0)).rejects.toThrow();
  });

  it('fetches quantization options with optional machineId query param', async () => {
    const machineId = '00000000-0000-0000-0000-000000000001';
    fetchMock.mockResolvedValueOnce(jsonResponse({ items: [] }, 200));

    await listQuantizationOptions({ engine: 'llama.cpp', machineId });

    expect(fetchMock).toHaveBeenCalledWith(
      `/api/lab/quantizations/options?engine=llama.cpp&machineId=${machineId}`,
      expect.objectContaining({ method: 'GET', credentials: 'include' }),
    );
  });

  it('lists quantization history runs with limit/offset and surfaces 503 lab_database_unavailable', async () => {
    const historyFixture = {
      items: [
        {
          id: 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
          jobId: '55555555-5555-4555-8555-555555555555',
          sourceModel: 'Qwen/Qwen3-0.6B',
          method: 'gguf',
          format: 'Q8_0',
          engine: 'llama.cpp',
          calibrationDataset: null,
          recipeHash: '3fa9c2abcdef1234567890abcdefc210',
          machineId: '00000000-0000-0000-0000-000000000001',
          status: 'succeeded',
          errorCode: null,
          message: null,
          createdAt: '2026-11-26T12:00:00Z',
          durationSeconds: 72,
          artifactId: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
        },
      ],
      total: 1,
    };

    fetchMock
      .mockResolvedValueOnce(jsonResponse(historyFixture, 200))
      .mockResolvedValueOnce(
        jsonResponse(
          { detail: { code: 'lab_database_unavailable', message: 'History DB offline' } },
          503,
        ),
      );

    const page = await listQuantizations(10, 20);
    expect(page).toEqual(historyFixture);
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/lab/quantizations?limit=10&offset=20',
      expect.objectContaining({ method: 'GET', credentials: 'include' }),
    );

    await expect(listQuantizations(10, 0)).rejects.toMatchObject({
      status: 503,
      code: 'lab_database_unavailable',
    });
  });
});
