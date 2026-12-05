import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, clearCsrfToken } from '@/lib/http';
import {
  getTrainingGate,
  getTrainingRun,
  importTrainingDataset,
  listTrainingDatasets,
  listTrainingRuns,
  startTrainingRun,
} from './api';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('training api (P6.6)', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('fetches training gate with method and optional machineId and validates camelCase shape', async () => {
    const qloraGate = {
      method: 'qlora',
      allowed: true,
      requiredVramGb: 6,
      freeVramGb: 8.5,
      reason: null,
    };
    const lora16Gate = {
      method: 'lora16',
      allowed: false,
      requiredVramGb: 12,
      freeVramGb: 8.5,
      reason: 'Free VRAM 8.5 GB is below 12 GB required for 16-bit LoRA.',
    };
    const machineId = '00000000-0000-0000-0000-000000000001';

    fetchMock
      .mockResolvedValueOnce(jsonResponse(qloraGate, 200))
      .mockResolvedValueOnce(jsonResponse(lora16Gate, 200))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'machine_not_found', message: 'Machine not found.' } }, 404),
      )
      .mockResolvedValueOnce(jsonResponse({ method: 'qlora', allowed: true }, 200));

    const first = await getTrainingGate('qlora');
    expect(first).toEqual(qloraGate);
    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      '/api/lab/training/gate?method=qlora',
      expect.objectContaining({ method: 'GET', credentials: 'include' }),
    );

    const second = await getTrainingGate('lora16', machineId);
    expect(second).toEqual(lora16Gate);
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      `/api/lab/training/gate?method=lora16&machineId=${machineId}`,
      expect.objectContaining({ method: 'GET', credentials: 'include' }),
    );

    await expect(getTrainingGate('qlora', machineId)).rejects.toMatchObject({
      status: 404,
      code: 'machine_not_found',
      message: 'Machine not found.',
    });

    await expect(getTrainingGate('qlora')).rejects.toThrow();
  });

  it('imports JSONL dataset via multipart FormData with X-CSRF-Token and surfaces 413/422 domain errors', async () => {
    const datasetFixture = {
      id: '22222222-2222-4222-8222-222222222222',
      name: 'alpaca-clean',
      format: 'instruction',
      rows: 120,
      sizeBytes: 48200,
      sha256: 'a'.repeat(64),
      createdAt: '2026-12-05T10:00:00Z',
    };

    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-train-1' }, 200))
      .mockResolvedValueOnce(jsonResponse(datasetFixture, 201))
      .mockResolvedValueOnce(
        jsonResponse(
          { detail: { code: 'dataset_too_large', message: 'Dataset exceeds 50 MB limit.' } },
          413,
        ),
      )
      .mockResolvedValueOnce(
        jsonResponse(
          {
            detail: {
              code: 'dataset_invalid',
              message: 'Line 4: expected prompt and completion or messages.',
            },
          },
          422,
        ),
      );

    const file = new File(['{"prompt":"hi","completion":"hello"}\n'], 'sample.jsonl', {
      type: 'application/jsonl',
    });

    const imported = await importTrainingDataset({ file, name: 'alpaca-clean' });
    expect(imported).toEqual(datasetFixture);

    const postCall = fetchMock.mock.calls[1]!;
    expect(postCall[0]).toBe('/api/lab/training-datasets');
    const init = postCall[1]!;
    expect(init.method).toBe('POST');
    expect(init.credentials).toBe('include');
    const headers = new Headers(init.headers);
    expect(headers.get('X-CSRF-Token')).toBe('csrf-train-1');
    expect(init.body).toBeInstanceOf(FormData);
    const formData = init.body as FormData;
    expect(formData.get('file')).toBe(file);
    expect(formData.get('name')).toBe('alpaca-clean');

    await expect(importTrainingDataset({ file })).rejects.toMatchObject({
      status: 413,
      code: 'dataset_too_large',
      message: 'Dataset exceeds 50 MB limit.',
    });

    await expect(importTrainingDataset({ file })).rejects.toMatchObject({
      status: 422,
      code: 'dataset_invalid',
      message: 'Line 4: expected prompt and completion or messages.',
    });
  });

  it('lists training datasets with limit and offset pagination', async () => {
    const listFixture = {
      items: [
        {
          id: '22222222-2222-4222-8222-222222222222',
          name: 'chat-turns.jsonl',
          format: 'chat',
          rows: 64,
          sizeBytes: 24576,
          sha256: 'b'.repeat(64),
          createdAt: '2026-12-05T11:00:00Z',
        },
      ],
      total: 1,
    };

    fetchMock
      .mockResolvedValueOnce(jsonResponse(listFixture, 200))
      .mockResolvedValueOnce(
        jsonResponse(
          { detail: { code: 'lab_database_unavailable', message: 'Lab DB offline' } },
          503,
        ),
      );

    const page = await listTrainingDatasets(20, 40);
    expect(page).toEqual(listFixture);
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/lab/training-datasets?limit=20&offset=40',
      expect.objectContaining({ method: 'GET', credentials: 'include' }),
    );

    await expect(listTrainingDatasets(20, 0)).rejects.toMatchObject({
      status: 503,
      code: 'lab_database_unavailable',
    });
  });

  it('starts training run with Zod-validated TrainingCreate payload and X-CSRF-Token', async () => {
    const jobFixture = {
      id: '55555555-5555-4555-8555-555555555555',
      kind: 'training',
      machineId: '00000000-0000-0000-0000-000000000001',
      status: 'queued',
      progress: 0,
      message: null,
      createdAt: '2026-12-05T12:00:00Z',
    };

    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-run-1' }, 200))
      .mockResolvedValueOnce(jsonResponse(jobFixture, 202))
      .mockResolvedValueOnce(
        jsonResponse(
          { detail: { code: 'training_running', message: 'A training job is already active.' } },
          409,
        ),
      )
      .mockResolvedValueOnce(
        jsonResponse({ detail: [{ loc: ['body', 'rank'], msg: 'Input should be >= 4' }] }, 422),
      );

    const payload = {
      baseModel: 'meta-llama/Llama-3.2-1B-Instruct',
      datasetId: '22222222-2222-4222-8222-222222222222',
      machineId: '00000000-0000-0000-0000-000000000001',
      method: 'qlora' as const,
      rank: 16,
      alpha: 32,
      learningRate: 0.0002,
      epochs: 2,
      batchSize: 4,
      maxSeqLength: 1024,
      maxSteps: null,
      seed: 42,
    };

    const job = await startTrainingRun(payload);
    expect(job).toEqual(jobFixture);

    const postCall = fetchMock.mock.calls[1]!;
    expect(postCall[0]).toBe('/api/lab/training-runs');
    const init = postCall[1]!;
    expect(init.method).toBe('POST');
    expect(init.credentials).toBe('include');
    const headers = new Headers(init.headers);
    expect(headers.get('X-CSRF-Token')).toBe('csrf-run-1');
    expect(JSON.parse(init.body as string)).toEqual(payload);

    await expect(startTrainingRun(payload)).rejects.toMatchObject({
      status: 409,
      code: 'training_running',
    });

    let caught: unknown;
    try {
      await startTrainingRun(payload);
    } catch (error) {
      caught = error;
    }
    expect(caught).toBeInstanceOf(ApiError);
    expect(caught).toMatchObject({
      status: 422,
      code: 'validation_error',
      validationErrors: [{ loc: ['body', 'rank'], msg: 'Input should be >= 4' }],
    });
  });

  it('lists training runs and fetches single run detail with 404 training_run_not_found', async () => {
    const runFixture = {
      id: '77777777-7777-4777-8777-777777777777',
      jobId: '55555555-5555-4555-8555-555555555555',
      baseModel: 'meta-llama/Llama-3.2-1B-Instruct',
      datasetId: '22222222-2222-4222-8222-222222222222',
      machineId: '00000000-0000-0000-0000-000000000001',
      params: {
        method: 'qlora' as const,
        rank: 16,
        alpha: 32,
        learningRate: 0.0002,
        epochs: 1,
        batchSize: 4,
        maxSeqLength: 1024,
        maxSteps: 10,
        seed: 42,
      },
      status: 'succeeded' as const,
      errorCode: null,
      message: null,
      createdAt: '2026-12-05T12:00:00Z',
      durationSeconds: 95,
      finalLoss: 0.8421,
      adapterArtifactId: '99999999-9999-4999-8999-999999999999',
    };

    fetchMock
      .mockResolvedValueOnce(jsonResponse({ items: [runFixture], total: 1 }, 200))
      .mockResolvedValueOnce(jsonResponse(runFixture, 200))
      .mockResolvedValueOnce(
        jsonResponse(
          { detail: { code: 'training_run_not_found', message: 'Training run not found.' } },
          404,
        ),
      );

    const list = await listTrainingRuns(25, 0);
    expect(list).toEqual({ items: [runFixture], total: 1 });
    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      '/api/lab/training-runs?limit=25&offset=0',
      expect.objectContaining({ method: 'GET', credentials: 'include' }),
    );

    const detail = await getTrainingRun(runFixture.id);
    expect(detail).toEqual(runFixture);
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      `/api/lab/training-runs/${runFixture.id}`,
      expect.objectContaining({ method: 'GET', credentials: 'include' }),
    );

    await expect(getTrainingRun(runFixture.id)).rejects.toMatchObject({
      status: 404,
      code: 'training_run_not_found',
    });
  });
});
