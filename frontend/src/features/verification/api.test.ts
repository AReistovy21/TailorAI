import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, clearCsrfToken } from '@/lib/http';
import {
  getSandboxStatus,
  parseVerificationLogs,
  parseVerifiedGenerationLogs,
  startVerification,
  startVerifiedGeneration,
} from './api';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

const JOB_VERIFICATION = {
  id: '11111111-1111-4111-8111-111111111111',
  kind: 'verification',
  machineId: '00000000-0000-0000-0000-000000000001',
  status: 'queued' as const,
  progress: 0,
  message: null,
  createdAt: '2026-12-05T10:00:00Z',
};

const JOB_VERIFIED_GEN = {
  id: '22222222-2222-4222-8222-222222222222',
  kind: 'verified_generation',
  machineId: '00000000-0000-0000-0000-000000000001',
  status: 'queued' as const,
  progress: 0,
  message: null,
  createdAt: '2026-12-05T10:05:00Z',
};

describe('verification api (P7.4)', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('fetches sandbox status with and without machineId and validates SandboxStatus', async () => {
    const statusPayload = {
      available: true,
      runtime: 'podman' as const,
      imagePresent: true,
      rootless: true,
      reason: null,
    };
    fetchMock
      .mockResolvedValueOnce(jsonResponse(statusPayload, 200))
      .mockResolvedValueOnce(
        jsonResponse({ ...statusPayload, available: false, runtime: null, rootless: false, reason: 'Docker not found' }, 200),
      );

    const first = await getSandboxStatus();
    expect(first).toEqual(statusPayload);
    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      '/api/lab/sandbox',
      expect.objectContaining({ method: 'GET', credentials: 'include' }),
    );

    const second = await getSandboxStatus('00000000-0000-0000-0000-000000000001');
    expect(second.available).toBe(false);
    expect(second.reason).toBe('Docker not found');
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      '/api/lab/sandbox?machineId=00000000-0000-0000-0000-000000000001',
      expect.objectContaining({ method: 'GET', credentials: 'include' }),
    );
  });

  it('surfaces 404 machine_not_found from getSandboxStatus', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ detail: { code: 'machine_not_found', message: 'Unknown machine' } }, 404),
    );

    await expect(
      getSandboxStatus('99999999-9999-4999-8999-999999999999'),
    ).rejects.toMatchObject({
      status: 404,
      code: 'machine_not_found',
      message: 'Unknown machine',
    });
  });

  it('starts a verification job with CSRF token and camelCase payload', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-verify-1' }, 200))
      .mockResolvedValueOnce(jsonResponse(JOB_VERIFICATION, 202));

    const job = await startVerification({
      language: 'python',
      code: 'print(1 + 1)\n',
      gates: ['syntax', 'lint', 'execute'],
      timeoutSeconds: 45,
      machineId: '00000000-0000-0000-0000-000000000001',
    });

    expect(job).toEqual(JOB_VERIFICATION);
    const postCall = fetchMock.mock.calls[1]!;
    expect(postCall[0]).toBe('/api/lab/verifications');
    const init = postCall[1]!;
    expect(init.method).toBe('POST');
    expect(init.credentials).toBe('include');
    const headers = new Headers(init.headers);
    expect(headers.get('X-CSRF-Token')).toBe('csrf-verify-1');
    expect(JSON.parse(init.body as string)).toEqual({
      language: 'python',
      code: 'print(1 + 1)\n',
      gates: ['syntax', 'lint', 'execute'],
      timeoutSeconds: 45,
      machineId: '00000000-0000-0000-0000-000000000001',
    });
  });

  it('surfaces 409 domain errors and 422 validation errors from startVerification', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-verify-2' }, 200))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'sandbox_unavailable', message: 'Sandbox down' } }, 409),
      )
      .mockResolvedValueOnce(
        jsonResponse({ detail: [{ loc: ['body', 'timeoutSeconds'], msg: 'Must be <= 900' }] }, 422),
      );

    await expect(
      startVerification({
        language: 'python',
        code: 'x = 1',
        gates: ['syntax', 'execute'],
      }),
    ).rejects.toMatchObject({
      status: 409,
      code: 'sandbox_unavailable',
      message: 'Sandbox down',
    });

    let caught: unknown;
    try {
      await startVerification({
        language: 'python',
        code: 'x = 1',
        gates: ['syntax'],
      });
    } catch (err) {
      caught = err;
    }
    expect(caught).toBeInstanceOf(ApiError);
    expect(caught).toMatchObject({
      status: 422,
      code: 'validation_error',
      validationErrors: [{ loc: ['body', 'timeoutSeconds'], msg: 'Must be <= 900' }],
    });
  });

  it('starts a verified generation job with CSRF token and rejects forbidden P7.1 grammar fields', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-vgen-1' }, 200))
      .mockResolvedValueOnce(jsonResponse(JOB_VERIFIED_GEN, 202));

    const job = await startVerifiedGeneration({
      engine: 'llama.cpp',
      modelFile: 'Qwen/Qwen2.5-0.5B-Instruct/qwen.gguf',
      prompt: 'Write a python function add(a, b)',
      maxTokens: 512,
      context: 4096,
      promptFormat: 'chat',
      language: 'python',
      gates: ['syntax', 'lint'],
      timeoutSeconds: 60,
      maxAttempts: 3,
      temperatureStart: 0.2,
      temperatureStep: 0.2,
    });

    expect(job).toEqual(JOB_VERIFIED_GEN);
    const postCall = fetchMock.mock.calls[1]!;
    expect(postCall[0]).toBe('/api/lab/verified-generations');
    const body = JSON.parse(postCall[1]!.body as string) as Record<string, unknown>;
    expect(body).toEqual({
      engine: 'llama.cpp',
      modelFile: 'Qwen/Qwen2.5-0.5B-Instruct/qwen.gguf',
      prompt: 'Write a python function add(a, b)',
      maxTokens: 512,
      context: 4096,
      promptFormat: 'chat',
      language: 'python',
      gates: ['syntax', 'lint'],
      timeoutSeconds: 60,
      maxAttempts: 3,
      temperatureStart: 0.2,
      temperatureStep: 0.2,
    });
    expect('grammar' in body).toBe(false);
    expect('jsonSchema' in body).toBe(false);
  });

  it('parses verification and verified-generation job log lines cleanly', () => {
    const verifyResult = parseVerificationLogs([
      { seq: 0, line: JSON.stringify({ gate: 'syntax', passed: true, message: 'OK' }) },
      { seq: 1, line: JSON.stringify({ gate: 'lint', passed: false, message: 'F401 unused import' }) },
      { seq: 2, line: 'not-json-line' },
      { seq: 3, line: JSON.stringify({ done: { passed: false, failedGate: 'lint' } }) },
    ]);

    expect(verifyResult.gates).toEqual([
      { gate: 'syntax', passed: true, message: 'OK' },
      { gate: 'lint', passed: false, message: 'F401 unused import' },
    ]);
    expect(verifyResult.done).toEqual({ passed: false, failedGate: 'lint' });

    const genResult = parseVerifiedGenerationLogs([
      {
        seq: 0,
        line: JSON.stringify({
          attempt: 1,
          temperature: 0.2,
          gates: [{ gate: 'syntax', passed: false, message: 'SyntaxError line 2' }],
        }),
      },
      {
        seq: 1,
        line: JSON.stringify({
          attempt: 2,
          temperature: 0.4,
          gates: [
            { gate: 'syntax', passed: true, message: '' },
            { gate: 'execute', passed: true, message: '42' },
          ],
        }),
      },
      {
        seq: 2,
        line: JSON.stringify({
          done: { passed: true, attempts: 2, code: 'print(42)', codeTruncated: false },
        }),
      },
    ]);

    expect(genResult.attempts).toHaveLength(2);
    expect(genResult.attempts[0]).toMatchObject({ attempt: 1, temperature: 0.2 });
    expect(genResult.attempts[1]).toMatchObject({ attempt: 2, temperature: 0.4 });
    expect(genResult.done).toEqual({
      passed: true,
      attempts: 2,
      code: 'print(42)',
      codeTruncated: false,
    });
  });
});
