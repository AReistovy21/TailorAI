import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, clearCsrfToken } from '@/lib/http';
import {
  createInferenceProfile,
  deleteInferenceProfile,
  getInferenceProfile,
  listInferenceProfiles,
  updateInferenceProfile,
} from './api';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

const PROFILE_FIXTURE = {
  id: '11111111-1111-4111-8111-111111111111',
  name: 'Ragionamento veloce',
  engine: 'llama.cpp',
  kvCacheType: 'q8_0',
  cudaGraphs: true,
  contextSize: 32768,
  temperature: 0.2,
  topP: 0.9,
  topK: null,
  createdAt: '2026-11-28T00:10:00Z',
  updatedAt: '2026-11-28T00:15:00Z',
};

describe('inference profiles api (P2.10d)', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('lists inference profiles with limit and offset paging', async () => {
    const listBody = { items: [PROFILE_FIXTURE], total: 1 };
    fetchMock.mockResolvedValueOnce(jsonResponse(listBody, 200));

    const result = await listInferenceProfiles(20, 40);

    expect(result).toEqual(listBody);
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/lab/inference-profiles?limit=20&offset=40',
      expect.objectContaining({ method: 'GET', credentials: 'include' }),
    );
  });

  it('gets a single inference profile by id and surfaces 404 profile_not_found', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(PROFILE_FIXTURE, 200))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'profile_not_found', message: 'Profile not found' } }, 404),
      );

    const profile = await getInferenceProfile(PROFILE_FIXTURE.id);
    expect(profile).toEqual(PROFILE_FIXTURE);

    await expect(
      getInferenceProfile('22222222-2222-4222-8222-222222222222'),
    ).rejects.toMatchObject({
      status: 404,
      code: 'profile_not_found',
    });
  });

  it('creates an inference profile with CSRF token and strict contract payload', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-prof-1' }, 200))
      .mockResolvedValueOnce(jsonResponse(PROFILE_FIXTURE, 201));

    const created = await createInferenceProfile({
      name: 'Ragionamento veloce',
      engine: 'llama.cpp',
      kvCacheType: 'q8_0',
      cudaGraphs: true,
      contextSize: 32768,
      temperature: 0.2,
      topP: 0.9,
      topK: null,
    });

    expect(created).toEqual(PROFILE_FIXTURE);
    const postCall = fetchMock.mock.calls[1]!;
    expect(postCall[0]).toBe('/api/lab/inference-profiles');
    expect(postCall[1]?.method).toBe('POST');
    expect(postCall[1]?.credentials).toBe('include');
    const headers = new Headers(postCall[1]?.headers);
    expect(headers.get('X-CSRF-Token')).toBe('csrf-prof-1');
    expect(JSON.parse(postCall[1]?.body as string)).toEqual({
      name: 'Ragionamento veloce',
      engine: 'llama.cpp',
      kvCacheType: 'q8_0',
      cudaGraphs: true,
      contextSize: 32768,
      temperature: 0.2,
      topP: 0.9,
      topK: null,
    });
  });

  it('surfaces 409 profile_name_taken and 422 profile_invalid on create', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-prof-1' }, 200))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'profile_name_taken', message: 'Name taken' } }, 409),
      )
      .mockResolvedValueOnce(
        jsonResponse(
          {
            detail: {
              code: 'profile_invalid',
              message: 'CUDA graphs are not supported by transformers.',
            },
          },
          422,
        ),
      );

    await expect(
      createInferenceProfile({ name: 'Dup', engine: 'llama.cpp' }),
    ).rejects.toMatchObject({
      status: 409,
      code: 'profile_name_taken',
    });

    let invalidErr: unknown;
    try {
      await createInferenceProfile({
        name: 'Bad',
        engine: 'transformers',
        cudaGraphs: true,
      });
    } catch (error) {
      invalidErr = error;
    }

    expect(invalidErr).toBeInstanceOf(ApiError);
    expect(invalidErr).toMatchObject({
      status: 422,
      code: 'profile_invalid',
      message: 'CUDA graphs are not supported by transformers.',
    });
  });

  it('patches only changed fields including explicit null to clear optional values', async () => {
    const updatedFixture = {
      ...PROFILE_FIXTURE,
      name: 'Ragionamento v2',
      topP: null,
    };
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-prof-2' }, 200))
      .mockResolvedValueOnce(jsonResponse(updatedFixture, 200));

    const updated = await updateInferenceProfile(PROFILE_FIXTURE.id, {
      name: 'Ragionamento v2',
      topP: null,
    });

    expect(updated).toEqual(updatedFixture);
    const patchCall = fetchMock.mock.calls[1]!;
    expect(patchCall[0]).toBe(`/api/lab/inference-profiles/${PROFILE_FIXTURE.id}`);
    expect(patchCall[1]?.method).toBe('PATCH');
    expect(JSON.parse(patchCall[1]?.body as string)).toEqual({
      name: 'Ragionamento v2',
      topP: null,
    });
  });

  it('deletes an inference profile with CSRF and handles 404 profile_not_found', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-prof-3' }, 200))
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'profile_not_found', message: 'Not found' } }, 404),
      );

    await expect(deleteInferenceProfile(PROFILE_FIXTURE.id)).resolves.toBeUndefined();
    const deleteCall = fetchMock.mock.calls[1]!;
    expect(deleteCall[0]).toBe(`/api/lab/inference-profiles/${PROFILE_FIXTURE.id}`);
    expect(deleteCall[1]?.method).toBe('DELETE');
    const headers = new Headers(deleteCall[1]?.headers);
    expect(headers.get('X-CSRF-Token')).toBe('csrf-prof-3');

    await expect(deleteInferenceProfile(PROFILE_FIXTURE.id)).rejects.toMatchObject({
      status: 404,
      code: 'profile_not_found',
    });
  });
});
