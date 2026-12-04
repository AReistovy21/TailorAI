import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, clearCsrfToken } from '@/lib/http';
import { I18nProvider, LanguageSwitch } from '@/lib/i18n';
import { compareEvaluations, startEvaluation } from '../api';
import { EvaluationPage } from './EvaluationPage';

type Listener = (event: Event) => void;

class MockEventSource {
  static instances: MockEventSource[] = [];

  readonly url: string;
  readonly init: EventSourceInit | undefined;
  readonly close = vi.fn(() => {
    this.closed = true;
  });

  closed = false;
  private listeners = new Map<string, Set<Listener>>();

  constructor(url: string, init?: EventSourceInit) {
    this.url = url;
    this.init = init;
    MockEventSource.instances.push(this);
  }

  addEventListener(type: string, listener: Listener): void {
    const set = this.listeners.get(type) ?? new Set<Listener>();
    set.add(listener);
    this.listeners.set(type, set);
  }

  removeEventListener(type: string, listener: Listener): void {
    this.listeners.get(type)?.delete(listener);
  }

  emit(type: string, data?: string): void {
    const event = data !== undefined ? new MessageEvent(type, { data }) : new Event(type);
    const set = this.listeners.get(type);
    if (!set) {
      return;
    }
    for (const listener of set) {
      listener(event);
    }
  }
}

const ARTIFACT_LEFT = {
  id: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
  sourceModel: 'meta-llama/Llama-3.2-1B-Instruct',
  method: 'fp8',
  format: 'fp8',
  recipeHash: '1234567890abcdef1234567890abcdef',
  sizeBytes: 1200000000,
  sha256: 'a'.repeat(64),
  isFolder: true,
  createdAt: '2026-12-01T10:00:00Z',
};

const ARTIFACT_RIGHT = {
  id: 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
  sourceModel: 'meta-llama/Llama-3.2-1B-Instruct',
  method: 'awq',
  format: 'INT4',
  recipeHash: 'fedcba0987654321fedcba0987654321',
  sizeBytes: 680000000,
  sha256: 'b'.repeat(64),
  isFolder: true,
  createdAt: '2026-12-02T11:30:00Z',
};

const ARTIFACTS_FIXTURE = {
  items: [ARTIFACT_LEFT, ARTIFACT_RIGHT],
  total: 2,
};

const EVAL_JOB_FIXTURE = {
  id: '55555555-5555-4555-8555-555555555555',
  kind: 'evaluation',
  machineId: '00000000-0000-0000-0000-000000000001',
  status: 'queued' as const,
  progress: 0,
  message: null,
  createdAt: '2026-12-03T12:00:00Z',
};

const COMPARISON_FIXTURE = {
  deltas: [
    {
      kpiId: 'acc',
      unit: 'fraction',
      left: 0.72,
      right: 0.684,
      difference: -0.036,
      relative: -0.05,
      intervalsOverlap: true,
      warnings: ['config_hash_differs'],
    },
    {
      kpiId: 'acc_norm',
      unit: 'fraction',
      left: 0,
      right: 0.55,
      difference: 0.55,
      relative: null,
      intervalsOverlap: false,
      warnings: [],
    },
    {
      kpiId: 'perplexity',
      unit: 'ratio',
      left: 8.5,
      right: 9.1,
      difference: 0.6,
      relative: 0.070588,
      intervalsOverlap: null,
      warnings: ['env_hash_differs'],
    },
  ],
  onlyLeft: ['mmlu_stem'],
  onlyRight: ['arc_challenge'],
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

type FetchHandler = (url: string, init?: RequestInit) => Response | Promise<Response>;

function setupFetchMock(
  fetchMock: ReturnType<typeof vi.fn<typeof fetch>>,
  overrides: Record<string, FetchHandler | Array<FetchHandler>> = {},
) {
  const queues = new Map<string, Array<FetchHandler>>();
  for (const [key, val] of Object.entries(overrides)) {
    queues.set(key, Array.isArray(val) ? [...val] : [val]);
  }

  fetchMock.mockImplementation(async (input, init) => {
    const url = typeof input === 'string' ? input : input.toString();
    const queue = queues.get(url);
    if (queue && queue.length > 0) {
      const handler = queue.length > 1 ? queue.shift()! : queue[0]!;
      return handler(url, init);
    }

    if (url === '/api/auth/csrf') {
      return jsonResponse({ csrfToken: 'test-csrf-token' });
    }
    if (url.startsWith('/api/lab/artifacts')) {
      return jsonResponse(ARTIFACTS_FIXTURE);
    }
    return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
  });
}

function renderEvaluationPage() {
  return render(
    <MemoryRouter initialEntries={['/evaluation']}>
      <I18nProvider>
        <LanguageSwitch />
        <Routes>
          <Route path="/evaluation" element={<EvaluationPage />} />
          <Route path="/quantization" element={<div>Quantization Page</div>} />
          <Route path="/login" element={<h1>Accedi</h1>} />
        </Routes>
      </I18nProvider>
    </MemoryRouter>,
  );
}

describe('evaluation api (P3.8)', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('starts an evaluation job with CSRF token and returns 202 Job', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-eval-1' }, 200))
      .mockResolvedValueOnce(jsonResponse(EVAL_JOB_FIXTURE, 202));

    const job = await startEvaluation({
      artifactId: ARTIFACT_LEFT.id,
      benchmark: 'hellaswag',
      limit: 50,
    });

    expect(job).toEqual(EVAL_JOB_FIXTURE);
    const postCall = fetchMock.mock.calls[1]!;
    expect(postCall[0]).toBe('/api/lab/evaluations');
    const init = postCall[1]!;
    expect(init.method).toBe('POST');
    expect(init.credentials).toBe('include');
    const headers = new Headers(init.headers);
    expect(headers.get('X-CSRF-Token')).toBe('csrf-eval-1');
    expect(JSON.parse(init.body as string)).toEqual({
      artifactId: ARTIFACT_LEFT.id,
      benchmark: 'hellaswag',
      limit: 50,
    });
  });

  it('surfaces 404 artifact_not_found and 422 validation errors from startEvaluation', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-eval-1' }, 200))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'artifact_not_found', message: 'Artifact not found.' } }, 404),
      )
      .mockResolvedValueOnce(
        jsonResponse({ detail: [{ loc: ['body', 'benchmark'], msg: 'Field required' }] }, 422),
      );

    await expect(
      startEvaluation({ artifactId: ARTIFACT_LEFT.id, benchmark: 'hellaswag' }),
    ).rejects.toMatchObject({
      status: 404,
      code: 'artifact_not_found',
      message: 'Artifact not found.',
    });

    let caught: unknown;
    try {
      await startEvaluation({ artifactId: ARTIFACT_LEFT.id, benchmark: 'hellaswag' });
    } catch (error) {
      caught = error;
    }
    expect(caught).toBeInstanceOf(ApiError);
    expect(caught).toMatchObject({
      status: 422,
      code: 'validation_error',
      validationErrors: [{ loc: ['body', 'benchmark'], msg: 'Field required' }],
    });
  });

  it('compares two artifacts on a dataset and parses deltas, onlyLeft, onlyRight', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(COMPARISON_FIXTURE, 200));

    const result = await compareEvaluations({
      leftArtifactId: ARTIFACT_LEFT.id,
      rightArtifactId: ARTIFACT_RIGHT.id,
      dataset: 'hellaswag',
    });

    expect(result).toEqual(COMPARISON_FIXTURE);
    expect(fetchMock).toHaveBeenCalledWith(
      `/api/lab/evaluations/compare?leftArtifactId=${ARTIFACT_LEFT.id}&rightArtifactId=${ARTIFACT_RIGHT.id}&dataset=hellaswag`,
      expect.objectContaining({ method: 'GET', credentials: 'include' }),
    );
  });

  it('surfaces 409 domain errors from compareEvaluations', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        { detail: { code: 'no_records', message: 'A side of the comparison has no records' } },
        409,
      ),
    );

    await expect(
      compareEvaluations({
        leftArtifactId: ARTIFACT_LEFT.id,
        rightArtifactId: ARTIFACT_RIGHT.id,
        dataset: 'mmlu',
      }),
    ).rejects.toMatchObject({
      status: 409,
      code: 'no_records',
      message: 'A side of the comparison has no records',
    });
  });
});

describe('EvaluationPage (P3.8)', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    localStorage.clear();
    MockEventSource.instances = [];
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
    vi.stubGlobal('EventSource', MockEventSource);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('renders loading, empty artifacts with link to /quantization, error retry, and 401 redirect', async () => {
    const user = userEvent.setup();

    setupFetchMock(fetchMock, {
      '/api/lab/artifacts?limit=20&offset=0': [
        () =>
          jsonResponse(
            { detail: { code: 'lab_database_unavailable', message: 'Lab DB offline' } },
            503,
          ),
        () => jsonResponse({ items: [], total: 0 }),
      ],
    });

    const first = renderEvaluationPage();
    expect(await screen.findByText('lab_database_unavailable')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Riprova' }));
    expect(await screen.findByRole('link', { name: 'Vai a Quantizzazione' })).toHaveAttribute(
      'href',
      '/quantization',
    );
    first.unmount();

    setupFetchMock(fetchMock, {
      '/api/lab/artifacts?limit=20&offset=0': () =>
        jsonResponse({ detail: { code: 'not_authenticated', message: 'Login required' } }, 401),
    });

    renderEvaluationPage();
    expect(await screen.findByRole('heading', { name: 'Accedi' })).toBeInTheDocument();
  });

  it('validates benchmark input, starts POST /api/lab/evaluations, streams job progress & logs via JobProgressCard', async () => {
    const user = userEvent.setup();
    let capturedBody: unknown = null;

    setupFetchMock(fetchMock, {
      '/api/lab/evaluations': (_url, init) => {
        capturedBody = JSON.parse(String(init?.body ?? '{}'));
        return jsonResponse(EVAL_JOB_FIXTURE, 202);
      },
    });

    renderEvaluationPage();

    const artifactSelect = await screen.findByLabelText('Artefatto');
    expect(within(artifactSelect).getAllByRole('option')).toHaveLength(2);

    // Client-side validation blocks empty benchmark submit
    await user.click(screen.getByRole('button', { name: 'Avvia valutazione' }));
    expect(await screen.findByText('Inserisci il nome del benchmark.')).toBeInTheDocument();
    expect(capturedBody).toBeNull();

    await user.selectOptions(artifactSelect, ARTIFACT_RIGHT.id);
    await user.type(screen.getByLabelText('Benchmark'), 'hellaswag');
    await user.type(screen.getByLabelText('Limite esempi (opzionale)'), '25');
    await user.click(screen.getByRole('button', { name: 'Avvia valutazione' }));

    await waitFor(() => {
      expect(capturedBody).toEqual({
        artifactId: ARTIFACT_RIGHT.id,
        benchmark: 'hellaswag',
        limit: 25,
      });
    });

    expect(MockEventSource.instances).toHaveLength(1);
    const stream = MockEventSource.instances[0]!;
    expect(stream.url).toBe(`/api/lab/jobs/${EVAL_JOB_FIXTURE.id}/stream`);

    act(() => {
      stream.emit(
        'status',
        JSON.stringify({ status: 'running', progress: 45, message: 'Running hellaswag' }),
      );
      stream.emit('log', JSON.stringify({ seq: 1, line: 'Evaluating on hellaswag' }));
    });

    expect(await screen.findByText('45%')).toBeInTheDocument();
    expect(screen.getByText('Evaluating on hellaswag')).toBeInTheDocument();

    act(() => {
      stream.emit('log', JSON.stringify({ seq: 2, line: 'Stored 2 records.' }));
      stream.emit(
        'done',
        JSON.stringify({ status: 'succeeded', progress: 100, message: 'Evaluation completed' }),
      );
    });

    expect(await screen.findByText('100%')).toBeInTheDocument();
    expect(screen.getByText('Completato')).toBeInTheDocument();
    expect(screen.getByText('Stored 2 records.')).toBeInTheDocument();
  });

  it('displays 404 artifact_not_found, 422 field errors, and SSE evaluation_unsupported failure clearly', async () => {
    const user = userEvent.setup();
    const failJob = {
      ...EVAL_JOB_FIXTURE,
      id: '66666666-6666-4666-8666-666666666666',
    };

    setupFetchMock(fetchMock, {
      '/api/lab/evaluations': [
        () =>
          jsonResponse(
            { detail: { code: 'artifact_not_found', message: 'Artifact not found.' } },
            404,
          ),
        () =>
          jsonResponse(
            { detail: [{ loc: ['body', 'benchmark'], msg: 'Unknown benchmark task' }] },
            422,
          ),
        () => jsonResponse(failJob, 202),
      ],
    });

    renderEvaluationPage();
    await screen.findByLabelText('Artefatto');

    await user.type(screen.getByLabelText('Benchmark'), 'hellaswag');
    await user.click(screen.getByRole('button', { name: 'Avvia valutazione' }));

    const alert404 = await screen.findByRole('alert');
    expect(alert404).toHaveTextContent('artifact_not_found');
    expect(alert404).toHaveTextContent('Artifact not found.');

    await user.click(screen.getByRole('button', { name: 'Avvia valutazione' }));
    expect(await screen.findByText('Unknown benchmark task')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Avvia valutazione' }));
    await waitFor(() => {
      expect(MockEventSource.instances).toHaveLength(1);
    });

    const stream = MockEventSource.instances[0]!;
    act(() => {
      stream.emit(
        'error',
        JSON.stringify({
          status: 'failed',
          code: 'evaluation_unsupported',
          message: 'Only folder artifacts can be evaluated.',
        }),
      );
    });

    expect(await screen.findByText('evaluation_unsupported')).toBeInTheDocument();
    expect(screen.getByText('Only folder artifacts can be evaluated.')).toBeInTheDocument();
  });

  it('compares two artifacts and shows KPI deltas table (left, right, difference, relative, interval overlap, warnings) plus onlyLeft and onlyRight', async () => {
    const user = userEvent.setup();

    setupFetchMock(fetchMock, {
      [`/api/lab/evaluations/compare?leftArtifactId=${ARTIFACT_LEFT.id}&rightArtifactId=${ARTIFACT_RIGHT.id}&dataset=hellaswag`]:
        () => jsonResponse(COMPARISON_FIXTURE, 200),
    });

    renderEvaluationPage();

    const leftSelect = await screen.findByLabelText('Artefatto sinistro');
    const rightSelect = screen.getByLabelText('Artefatto destro');
    await user.selectOptions(leftSelect, ARTIFACT_LEFT.id);
    await user.selectOptions(rightSelect, ARTIFACT_RIGHT.id);
    await user.type(screen.getByLabelText('Dataset'), 'hellaswag');
    await user.click(screen.getByRole('button', { name: 'Confronta artefatti' }));

    const table = await screen.findByRole('table');
    expect(table).toBeInTheDocument();

    const rows = within(table).getAllByRole('row');
    // header + 3 KPI rows
    expect(rows).toHaveLength(4);
    expect(within(table).getByText('acc')).toBeInTheDocument();
    expect(within(table).getByText('acc_norm')).toBeInTheDocument();
    expect(within(table).getByText('perplexity')).toBeInTheDocument();
    expect(within(table).getByText('config_hash_differs')).toBeInTheDocument();
    expect(within(table).getByText('env_hash_differs')).toBeInTheDocument();
    expect(within(table).getByText('Sì')).toBeInTheDocument();
    expect(within(table).getByText('No')).toBeInTheDocument();

    expect(screen.getByText('mmlu_stem')).toBeInTheDocument();
    expect(screen.getByText('arc_challenge')).toBeInTheDocument();

    // Switch live to English and verify headers/copy update without forbidden terms
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(screen.getByRole('heading', { name: 'Evaluation' })).toBeInTheDocument();
    expect(within(table).getByText('Yes')).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/\b(Suite|Fit)\b/);
  });

  it('shows DomainError messages clearly for compare 404 artifact_not_found and 409 codes', async () => {
    const user = userEvent.setup();

    setupFetchMock(fetchMock, {
      [`/api/lab/evaluations/compare?leftArtifactId=${ARTIFACT_LEFT.id}&rightArtifactId=${ARTIFACT_RIGHT.id}&dataset=hellaswag`]:
        [
          () =>
            jsonResponse(
              { detail: { code: 'artifact_not_found', message: 'Artifact not found.' } },
              404,
            ),
          () =>
            jsonResponse(
              {
                detail: {
                  code: 'no_records',
                  message: 'A side of the comparison has no records',
                },
              },
              409,
            ),
          () =>
            jsonResponse(
              {
                detail: {
                  code: 'dataset_mismatch',
                  message: 'The two sides use different datasets',
                },
              },
              409,
            ),
          () =>
            jsonResponse(
              {
                detail: {
                  code: 'catalog_mismatch',
                  message: 'KPI acc was measured with another catalog',
                },
              },
              409,
            ),
          () =>
            jsonResponse(
              {
                detail: {
                  code: 'unit_mismatch',
                  message: 'KPI acc has two different units',
                },
              },
              409,
            ),
        ],
    });

    renderEvaluationPage();

    const leftSelect = await screen.findByLabelText('Artefatto sinistro');
    const rightSelect = screen.getByLabelText('Artefatto destro');
    await user.selectOptions(leftSelect, ARTIFACT_LEFT.id);
    await user.selectOptions(rightSelect, ARTIFACT_RIGHT.id);
    await user.type(screen.getByLabelText('Dataset'), 'hellaswag');

    const compareButton = screen.getByRole('button', { name: 'Confronta artefatti' });

    const expectedErrors = [
      { code: 'artifact_not_found', message: 'Artifact not found.' },
      { code: 'no_records', message: 'A side of the comparison has no records' },
      { code: 'dataset_mismatch', message: 'The two sides use different datasets' },
      { code: 'catalog_mismatch', message: 'KPI acc was measured with another catalog' },
      { code: 'unit_mismatch', message: 'KPI acc has two different units' },
    ];

    for (const expected of expectedErrors) {
      await user.click(compareButton);
      await waitFor(() => {
        expect(screen.getByText(expected.code)).toBeInTheDocument();
        expect(screen.getByText(expected.message)).toBeInTheDocument();
      });
    }
  });
});
