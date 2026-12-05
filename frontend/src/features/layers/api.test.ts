import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, clearCsrfToken } from '@/lib/http';
import {
  createCalibrationSet,
  createMixedPlan,
  getLayerAnalysis,
  listCalibrationSets,
  listLayerAnalyses,
  startLayerAnalysis,
  startMixedQuantization,
} from './api';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

const CALIBRATION_SET_FIXTURE = {
  id: '11111111-1111-4111-8111-111111111111',
  profile: 'programmer' as const,
  name: 'programmer-70-abc123',
  sha256: 'a'.repeat(64),
  domainShare: 0.7,
  createdAt: '2026-12-04T10:00:00Z',
};

const ANALYSIS_FIXTURE = {
  id: '22222222-2222-4222-8222-222222222222',
  artifactId: '33333333-3333-4333-8333-333333333333',
  calibrationSetId: '11111111-1111-4111-8111-111111111111',
  tokens: 2048,
  layers: [
    { layer: 0, contribution: 0.81, expertFrequency: null },
    { layer: 1, contribution: 0.22, expertFrequency: [0.6, 0.4] },
    { layer: 2, contribution: 0.35, expertFrequency: [0.3, 0.7] },
    { layer: 3, contribution: 0.74, expertFrequency: null },
  ],
  configHash: 'c'.repeat(64),
  createdAt: '2026-12-04T11:00:00Z',
};

const MIXED_PLAN_FIXTURE = {
  analysisId: '22222222-2222-4222-8222-222222222222',
  layers: 4,
  baseBits: 4,
  tensorOverrides: {
    '^token_embd\\.weight$': 8,
    '^output\\.weight$': 8,
    '^blk\\.1\\.(?!attn_(v|output)\\.).*$': 3,
  },
  rules: [
    { pattern: '^token_embd\\.weight$', bits: 8, reason: 'sensitive' as const, layer: null },
    { pattern: '^output\\.weight$', bits: 8, reason: 'sensitive' as const, layer: null },
    {
      pattern: '^blk\\.1\\.(?!attn_(v|output)\\.).*$',
      bits: 3,
      reason: 'low_contribution' as const,
      layer: 1,
    },
  ],
  estimatedBitsPerWeight: 4.12,
};

const JOB_FIXTURE = {
  id: '44444444-4444-4444-8444-444444444444',
  kind: 'layer_analysis',
  machineId: '00000000-0000-0000-0000-000000000001',
  status: 'queued' as const,
  progress: 0,
  message: null,
  createdAt: '2026-12-04T12:00:00Z',
};

describe('layers API client (P5.1, P5.2, P5.3)', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('lists calibration sets with pagination query params', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ items: [CALIBRATION_SET_FIXTURE], total: 1 }, 200),
    );

    const res = await listCalibrationSets(10, 20);
    expect(res.items).toHaveLength(1);
    expect(res.total).toBe(1);
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/lab/calibration-sets?limit=10&offset=20',
      expect.objectContaining({ method: 'GET', credentials: 'include' }),
    );
  });

  it('creates a calibration set with CSRF header and validates payload via Zod', async () => {
    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') {
        return jsonResponse({ csrfToken: 'csrf-123' }, 200);
      }
      if (url === '/api/lab/calibration-sets' && init?.method === 'POST') {
        return jsonResponse(CALIBRATION_SET_FIXTURE, 201);
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    const created = await createCalibrationSet({ profile: 'programmer', domainShare: 0.7 });
    expect(created.name).toBe('programmer-70-abc123');

    const postCall = fetchMock.mock.calls.find(
      ([url]) => url === '/api/lab/calibration-sets',
    );
    expect(postCall).toBeDefined();
    const headers = new Headers(postCall?.[1]?.headers);
    expect(headers.get('X-CSRF-Token')).toBe('csrf-123');
    expect(JSON.parse(String(postCall?.[1]?.body))).toEqual({
      profile: 'programmer',
      domainShare: 0.7,
    });
  });

  it('lists and retrieves layer analyses matching P5.2 schema', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ items: [ANALYSIS_FIXTURE], total: 1 }, 200))
      .mockResolvedValueOnce(jsonResponse(ANALYSIS_FIXTURE, 200));

    const list = await listLayerAnalyses(20, 0);
    expect(list.items[0]?.layers[1]?.expertFrequency).toEqual([0.6, 0.4]);

    const one = await getLayerAnalysis(ANALYSIS_FIXTURE.id);
    expect(one.tokens).toBe(2048);
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      `/api/lab/layer-analyses/${ANALYSIS_FIXTURE.id}`,
      expect.objectContaining({ method: 'GET', credentials: 'include' }),
    );
  });

  it('starts layer analysis job with CSRF and surfaces 409 domain error', async () => {
    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') {
        return jsonResponse({ csrfToken: 'csrf-layers' }, 200);
      }
      return jsonResponse(
        {
          detail: {
            code: 'analysis_unsupported',
            message: 'Layer analysis requires a model folder artifact.',
          },
        },
        409,
      );
    });

    await expect(
      startLayerAnalysis({
        artifactId: ANALYSIS_FIXTURE.artifactId,
        calibrationSetId: ANALYSIS_FIXTURE.calibrationSetId,
        maxTokens: 1024,
      }),
    ).rejects.toMatchObject({
      status: 409,
      code: 'analysis_unsupported',
    });

    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') {
        return jsonResponse({ csrfToken: 'csrf-layers' }, 200);
      }
      return jsonResponse(JOB_FIXTURE, 202);
    });

    const job = await startLayerAnalysis({
      artifactId: ANALYSIS_FIXTURE.artifactId,
      calibrationSetId: ANALYSIS_FIXTURE.calibrationSetId,
    });
    expect(job.id).toBe(JOB_FIXTURE.id);
  });

  it('creates a mixed plan and surfaces 409 analysis_too_small', async () => {
    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') {
        return jsonResponse({ csrfToken: 'csrf-mixed' }, 200);
      }
      return jsonResponse(MIXED_PLAN_FIXTURE, 200);
    });

    const plan = await createMixedPlan({
      analysisId: ANALYSIS_FIXTURE.id,
      baseBits: 4,
      lowBits: 3,
      lowSharePercent: 25,
      sensitiveBits: 8,
    });
    expect(plan.estimatedBitsPerWeight).toBe(4.12);
    expect(plan.rules).toHaveLength(3);

    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          detail: {
            code: 'analysis_too_small',
            message: 'Need at least 4 decoder blocks.',
          },
        },
        409,
      ),
    );

    await expect(
      createMixedPlan({ analysisId: ANALYSIS_FIXTURE.id, baseBits: 4 }),
    ).rejects.toBeInstanceOf(ApiError);
  });

  it('starts gguf quantization with tensorOverrides and CSRF token', async () => {
    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') {
        return jsonResponse({ csrfToken: 'csrf-quant' }, 200);
      }
      return jsonResponse({ ...JOB_FIXTURE, kind: 'quantization' }, 202);
    });

    const job = await startMixedQuantization({
      sourceModel: 'meta-llama/Llama-3.2-1B-Instruct',
      method: 'gguf',
      format: 'Q4_K_M',
      engine: 'llama.cpp',
      calibrationDataset: 'programmer-70-abc123',
      tensorOverrides: {
        '^token_embd\\.weight$': 8,
        '^blk\\.1\\.(?!attn_(v|output)\\.).*$': 3,
      },
    });
    expect(job.kind).toBe('quantization');

    const postCall = fetchMock.mock.calls.find(
      ([url]) => url === '/api/lab/quantizations',
    );
    expect(postCall).toBeDefined();
    expect(JSON.parse(String(postCall?.[1]?.body))).toMatchObject({
      method: 'gguf',
      format: 'Q4_K_M',
      tensorOverrides: {
        '^token_embd\\.weight$': 8,
        '^blk\\.1\\.(?!attn_(v|output)\\.).*$': 3,
      },
    });
  });

  it('rejects invalid tensorOverrides bit widths client-side via Zod', async () => {
    await expect(
      startMixedQuantization({
        sourceModel: 'meta-llama/Llama-3.2-1B-Instruct',
        method: 'gguf',
        format: 'Q4_K_M',
        engine: 'llama.cpp',
        tensorOverrides: {
          '^output\\.weight$': 7,
        },
      }),
    ).rejects.toThrow();
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
