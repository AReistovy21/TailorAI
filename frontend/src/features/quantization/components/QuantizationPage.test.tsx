import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { clearCsrfToken } from '@/lib/http';
import { I18nProvider, LanguageSwitch } from '@/lib/i18n';
import { QuantizationPage } from './QuantizationPage';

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

const DOWNLOADS_FIXTURE = {
  items: [
    {
      id: '11111111-1111-4111-8111-111111111111',
      modelId: 'meta-llama/Llama-3.2-1B-Instruct',
      fileName: '',
      kind: 'folder' as const,
      sizeBytes: 2400000000,
      sha256: 'a'.repeat(64),
      status: 'succeeded' as const,
    },
    {
      id: '22222222-2222-4222-8222-222222222222',
      modelId: 'Qwen/Qwen2.5-0.5B-Instruct',
      fileName: 'qwen2.5-0.5b-Q4_K_M.gguf',
      kind: 'file' as const,
      sizeBytes: 450000000,
      sha256: 'b'.repeat(64),
      status: 'succeeded' as const,
    },
    {
      id: '33333333-3333-4333-8333-333333333333',
      modelId: 'Qwen/Qwen3-0.6B',
      fileName: '',
      kind: 'folder' as const,
      sizeBytes: 1200000000,
      sha256: 'c'.repeat(64),
      status: 'succeeded' as const,
    },
  ],
  total: 3,
};

const ENGINES_FIXTURE = {
  items: [
    {
      name: 'llama.cpp',
      version: 'b4123',
      installed: true,
      memoryOverheadBytes: 512000000,
      weightFormats: ['F16', 'Q4_K_M', 'Q8_0'],
      kvCacheTypes: ['f16', 'q8_0'],
      minGpuArch: {},
      maxTokenProbabilities: 128,
      supportsToolCalls: true,
    },
    {
      name: 'vllm',
      version: '0.6.3',
      installed: true,
      memoryOverheadBytes: 1024000000,
      weightFormats: ['AWQ', 'GPTQ'],
      kvCacheTypes: ['fp16', 'fp8'],
      minGpuArch: { AWQ: '8.0' },
      maxTokenProbabilities: 5,
      supportsToolCalls: true,
    },
  ],
  total: 2,
};

const OPTIONS_LLAMA_FIXTURE = {
  items: [
    {
      method: 'gguf',
      format: 'Q4_K_M',
      enabled: true,
      blockedReason: null,
      calibration: 'none' as const,
      typicalSeconds: 95,
    },
    {
      method: 'gguf',
      format: 'IQ4_XS',
      enabled: true,
      blockedReason: null,
      calibration: 'optional' as const,
      typicalSeconds: 180,
    },
    {
      method: 'awq',
      format: 'INT4',
      enabled: false,
      blockedReason: 'llama.cpp does not support AWQ artifacts.',
      calibration: 'required' as const,
      typicalSeconds: 420,
    },
  ],
};

const OPTIONS_VLLM_FIXTURE = {
  items: [
    {
      method: 'awq',
      format: 'INT4',
      enabled: true,
      blockedReason: null,
      calibration: 'required' as const,
      typicalSeconds: 420,
    },
  ],
};

const ARTIFACT_ONE = {
  id: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
  sourceModel: 'meta-llama/Llama-3.2-1B-Instruct',
  method: 'gguf',
  format: 'Q4_K_M',
  recipeHash: '1234567890abcdef1234567890abcdef',
  sizeBytes: 805306368,
  sha256: 'd'.repeat(64),
  createdAt: '2026-11-26T10:30:00Z',
};

const ARTIFACT_TWO = {
  id: 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
  sourceModel: 'Qwen/Qwen3-0.6B',
  method: 'gguf',
  format: 'Q8_0',
  recipeHash: 'fedcba0987654321fedcba0987654321',
  sizeBytes: 644245094,
  sha256: 'e'.repeat(64),
  createdAt: '2026-11-26T11:45:00Z',
};

const JOB_FIXTURE = {
  id: '55555555-5555-4555-8555-555555555555',
  kind: 'quantization',
  machineId: '00000000-0000-0000-0000-000000000001',
  status: 'queued' as const,
  progress: 0,
  message: null,
  createdAt: '2026-11-26T12:00:00Z',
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
    if (url.startsWith('/api/lab/models/downloads')) {
      return jsonResponse(DOWNLOADS_FIXTURE);
    }
    if (url.startsWith('/api/lab/engines')) {
      return jsonResponse(ENGINES_FIXTURE);
    }
    if (url.startsWith('/api/lab/quantizations/options?engine=vllm')) {
      return jsonResponse(OPTIONS_VLLM_FIXTURE);
    }
    if (url.startsWith('/api/lab/quantizations/options')) {
      return jsonResponse(OPTIONS_LLAMA_FIXTURE);
    }
    if (url.startsWith('/api/lab/artifacts')) {
      return jsonResponse({ items: [], total: 0 });
    }
    return jsonResponse({ detail: { code: 'not_found', message: `Unmocked ${url}` } }, 404);
  });
}

function renderQuantizationPage(withSwitch = false) {
  return render(
    <I18nProvider>
      <MemoryRouter initialEntries={['/quantization']}>
        <Routes>
          <Route
            path="/quantization"
            element={
              <>
                {withSwitch ? <LanguageSwitch /> : null}
                <QuantizationPage />
              </>
            }
          />
          <Route path="/setup" element={<div>Setup page</div>} />
          <Route path="/login" element={<div>Login page</div>} />
        </Routes>
      </MemoryRouter>
    </I18nProvider>,
  );
}

describe('QuantizationPage (P2.9)', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    localStorage.clear();
    MockEventSource.instances = [];
    vi.stubGlobal('EventSource', MockEventSource);
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('loads folder models, engines, and options; keeps blocked options visible but disabled with blockedReason', async () => {
    setupFetchMock(fetchMock);

    renderQuantizationPage();

    const modelSelect = await screen.findByLabelText(/Modello sorgente/i);
    const modelOptions = within(modelSelect).getAllByRole('option');
    expect(modelOptions.map((o) => (o as HTMLOptionElement).value)).toEqual([
      'meta-llama/Llama-3.2-1B-Instruct',
      'Qwen/Qwen3-0.6B',
    ]);
    // Single-file GGUF downloads cannot be quantized as a source folder.
    expect(within(modelSelect).queryByText(/Qwen2\.5-0\.5B-Instruct/)).not.toBeInTheDocument();

    const enabledRadio = await screen.findByRole('radio', { name: /gguf.*Q4_K_M/i });
    expect(enabledRadio).toBeEnabled();

    const blockedRadio = screen.getByRole('radio', { name: /awq.*INT4/i });
    expect(blockedRadio).toBeDisabled();
    expect(screen.getByText('llama.cpp does not support AWQ artifacts.')).toBeInTheDocument();
  });

  it('shows calibration dataset field only when optional/required and validates required calibration before POST', async () => {
    const user = userEvent.setup();
    setupFetchMock(fetchMock, {
      '/api/lab/quantizations': () => jsonResponse(JOB_FIXTURE, 202),
    });

    renderQuantizationPage();

    // Default selected option is gguf Q4_K_M (calibration: none)
    expect(await screen.findByRole('radio', { name: /gguf.*Q4_K_M/i })).toBeChecked();
    expect(screen.queryByLabelText(/Dataset di calibrazione/i)).not.toBeInTheDocument();

    // Select IQ4_XS (calibration: optional) -> field appears and is optional
    await user.click(screen.getByRole('radio', { name: /gguf.*IQ4_XS/i }));
    expect(screen.getByLabelText(/Dataset di calibrazione/i)).toBeInTheDocument();

    // Switch engine to vllm where awq INT4 is enabled and calibration: required
    await user.selectOptions(screen.getByLabelText(/Motore/i), 'vllm');
    expect(await screen.findByRole('radio', { name: /awq.*INT4/i })).toBeEnabled();

    const calibrationInput = screen.getByLabelText(/Dataset di calibrazione/i);
    expect(calibrationInput).toBeInTheDocument();

    // Submit empty -> validation blocks POST
    await user.click(screen.getByRole('button', { name: /Avvia quantizzazione/i }));
    expect(await screen.findByText(/calibrazione/i, { selector: 'p' })).toBeInTheDocument();
    expect(
      fetchMock.mock.calls.some(([url]) => url === '/api/lab/quantizations'),
    ).toBe(false);

    // Fill calibration dataset and submit -> POST succeeds
    await user.type(calibrationInput, 'wikitext-2-raw-v1');
    await user.click(screen.getByRole('button', { name: /Avvia quantizzazione/i }));

    await waitFor(() => {
      const postCall = fetchMock.mock.calls.find(([url]) => url === '/api/lab/quantizations');
      expect(postCall).toBeDefined();
      const body = JSON.parse(postCall![1]!.body as string);
      expect(body).toEqual({
        sourceModel: 'meta-llama/Llama-3.2-1B-Instruct',
        method: 'awq',
        format: 'INT4',
        engine: 'vllm',
        calibrationDataset: 'wikitext-2-raw-v1',
      });
    });
  });

  it('submits recipe, streams live progress and log lines via EventSource, and refreshes artifacts when done', async () => {
    const user = userEvent.setup();
    setupFetchMock(fetchMock, {
      '/api/lab/quantizations': () => jsonResponse(JOB_FIXTURE, 202),
      '/api/lab/artifacts?limit=20&offset=0': [
        () => jsonResponse({ items: [], total: 0 }, 200),
        () => jsonResponse({ items: [ARTIFACT_ONE], total: 1 }, 200),
      ],
    });

    renderQuantizationPage();
    expect(await screen.findByRole('radio', { name: /gguf.*Q4_K_M/i })).toBeChecked();

    await user.click(screen.getByRole('button', { name: /Avvia quantizzazione/i }));

    await waitFor(() => {
      expect(MockEventSource.instances).toHaveLength(1);
    });
    const source = MockEventSource.instances[0]!;
    expect(source.url).toBe(`/api/lab/jobs/${JOB_FIXTURE.id}/stream`);
    expect(source.init).toEqual({ withCredentials: true });

    act(() => {
      source.emit(
        'status',
        JSON.stringify({ status: 'running', progress: 55, message: 'Quantizzazione pesi' }),
      );
      source.emit('log', JSON.stringify({ seq: 0, line: 'convert_hf_to_gguf: loading' }));
      source.emit('log', JSON.stringify({ seq: 1, line: 'llama-quantize: Q4_K_M pass' }));
    });

    expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '55');
    expect(screen.getByText('55%')).toBeInTheDocument();
    expect(screen.getByText('convert_hf_to_gguf: loading')).toBeInTheDocument();
    expect(screen.getByText('llama-quantize: Q4_K_M pass')).toBeInTheDocument();

    act(() => {
      source.emit(
        'done',
        JSON.stringify({ status: 'succeeded', progress: 100, message: 'Completato' }),
      );
    });

    expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '100');
    expect(screen.getByText('100%')).toBeInTheDocument();
    expect(source.close).toHaveBeenCalledTimes(1);

    // Artifacts refreshed automatically after job succeeded
    const artifactsSection = screen.getByRole('region', { name: /Artefatti quantizzati/i });
    expect(
      await within(artifactsSection).findByText('meta-llama/Llama-3.2-1B-Instruct'),
    ).toBeInTheDocument();
    expect(within(artifactsSection).getByText('Q4_K_M')).toBeInTheDocument();
    expect(within(artifactsSection).getByTitle(ARTIFACT_ONE.recipeHash)).toBeInTheDocument();
    expect(within(artifactsSection).getByTitle(ARTIFACT_ONE.sha256)).toBeInTheDocument();
    expect(within(artifactsSection).getByText(/768(?:\.|,)0 MiB/)).toBeInTheDocument();
  });

  it('displays domain error code and message when job fails or POST returns 404/422/503', async () => {
    const user = userEvent.setup();
    setupFetchMock(fetchMock, {
      '/api/lab/quantizations': [
        () =>
          jsonResponse(
            {
              detail: {
                code: 'recipe_invalid',
                message: 'Calibration missing; GPU arch too old.',
              },
            },
            422,
          ),
        () =>
          jsonResponse(
            {
              detail: {
                code: 'source_not_downloaded',
                message: 'Model folder is missing on disk.',
              },
            },
            404,
          ),
        () =>
          jsonResponse(
            {
              detail: {
                code: 'lab_database_unavailable',
                message: 'Lab database offline.',
              },
            },
            503,
          ),
        () => jsonResponse(JOB_FIXTURE, 202),
      ],
    });

    renderQuantizationPage();
    expect(await screen.findByRole('radio', { name: /gguf.*Q4_K_M/i })).toBeChecked();

    // 422 recipe_invalid
    await user.click(screen.getByRole('button', { name: /Avvia quantizzazione/i }));
    const alert422 = await screen.findByRole('alert');
    expect(alert422).toHaveTextContent('recipe_invalid');
    expect(alert422).toHaveTextContent('Calibration missing; GPU arch too old.');

    // 404 source_not_downloaded
    await user.click(screen.getByRole('button', { name: /Avvia quantizzazione/i }));
    const alert404 = await screen.findByRole('alert');
    expect(alert404).toHaveTextContent('source_not_downloaded');
    expect(alert404).toHaveTextContent('Model folder is missing on disk.');

    // 503 lab_database_unavailable
    await user.click(screen.getByRole('button', { name: /Avvia quantizzazione/i }));
    const alert503 = await screen.findByRole('alert');
    expect(alert503).toHaveTextContent('lab_database_unavailable');
    expect(alert503).toHaveTextContent('Lab database offline.');

    // 202 then SSE job failure
    await user.click(screen.getByRole('button', { name: /Avvia quantizzazione/i }));
    await waitFor(() => {
      expect(MockEventSource.instances).toHaveLength(1);
    });
    const source = MockEventSource.instances[0]!;
    act(() => {
      source.emit(
        'error',
        JSON.stringify({
          status: 'failed',
          code: 'quantization_failed',
          message: 'Conversion crashed at step 3.',
        }),
      );
    });

    const jobAlert = await screen.findByRole('alert');
    expect(jobAlert).toHaveTextContent('quantization_failed');
    expect(jobAlert).toHaveTextContent('Conversion crashed at step 3.');
  });

  it('paginates artifacts with limit/offset, handles 503 retry, empty folder state, and 401 redirect', async () => {
    const user = userEvent.setup();
    setupFetchMock(fetchMock, {
      '/api/lab/artifacts?limit=20&offset=0': [
        () =>
          jsonResponse(
            { detail: { code: 'lab_database_unavailable', message: 'Database down' } },
            503,
          ),
        () => jsonResponse({ items: [ARTIFACT_ONE], total: 25 }, 200),
        () => jsonResponse({ items: [ARTIFACT_ONE], total: 25 }, 200),
      ],
      '/api/lab/artifacts?limit=20&offset=20': () =>
        jsonResponse({ items: [ARTIFACT_TWO], total: 25 }, 200),
    });

    renderQuantizationPage(true);

    // 503 error in artifacts panel with retry
    const artifactsRegion = screen.getByRole('region', { name: /Artefatti quantizzati/i });
    const alert = await within(artifactsRegion).findByRole('alert');
    expect(alert).toHaveTextContent('lab_database_unavailable');
    await user.click(within(alert).getByRole('button', { name: 'Riprova' }));

    expect(
      await within(artifactsRegion).findByText('meta-llama/Llama-3.2-1B-Instruct'),
    ).toBeInTheDocument();
    expect(within(artifactsRegion).getByText('1–1 di 25')).toBeInTheDocument();

    // Next page
    await user.click(within(artifactsRegion).getByRole('button', { name: 'Successivo' }));
    expect(await within(artifactsRegion).findByText('Qwen/Qwen3-0.6B')).toBeInTheDocument();

    // Previous page
    await user.click(within(artifactsRegion).getByRole('button', { name: 'Precedente' }));
    expect(
      await within(artifactsRegion).findByText('meta-llama/Llama-3.2-1B-Instruct'),
    ).toBeInTheDocument();

    // Language switch to EN
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(screen.getByRole('heading', { name: 'Quantization' })).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/\b(Suite|Fit)\b/);
  });

  it('shows empty downloaded folders state with link to /setup and redirects on 401', async () => {
    setupFetchMock(fetchMock, {
      '/api/lab/models/downloads?limit=100&offset=0': () =>
        jsonResponse({ items: [DOWNLOADS_FIXTURE.items[1]], total: 1 }, 200),
    });

    const first = renderQuantizationPage();
    expect(await screen.findByText(/Nessun modello scaricato come cartella/i)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Modelli/i })).toHaveAttribute('href', '/setup');
    first.unmount();

    setupFetchMock(fetchMock, {
      '/api/lab/models/downloads?limit=100&offset=0': () =>
        jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in' } }, 401),
    });
    renderQuantizationPage();
    expect(await screen.findByText('Login page')).toBeInTheDocument();
  });
});
