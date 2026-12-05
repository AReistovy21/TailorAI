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

const MACHINES_FIXTURE = {
  items: [
    {
      id: '00000000-0000-0000-0000-000000000001',
      name: 'Lio',
      isLocal: true,
      status: 'online' as const,
      hardware: {
        os: 'Windows',
        osVersion: '11',
        cpuCount: 16,
        ramTotalBytes: 34359738368,
        diskFreeBytes: 100000000000,
        gpus: [],
      },
    },
  ],
  total: 1,
};

const ENGINES_FIXTURE = {
  items: [
    {
      name: 'managed',
      version: '1.0',
      installed: true,
      memoryOverheadBytes: 0,
      weightFormats: ['safetensors'],
      kvCacheTypes: ['f16'],
      minGpuArch: {},
      maxTokenProbabilities: 0,
      supportsToolCalls: false,
      cudaGraphs: false,
    },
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
      cudaGraphs: true,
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
      cudaGraphs: true,
    },
  ],
  total: 3,
};

const OPTIONS_LLAMA_FIXTURE = {
  items: [
    {
      method: 'gguf',
      label: 'GGUF',
      output: 'file' as const,
      format: 'IQ4_XS',
      enabled: false,
      blockedReason: 'Needs a calibration dataset',
      calibration: 'required' as const,
      typicalSeconds: 180,
    },
    {
      method: 'gguf',
      label: 'GGUF',
      output: 'file' as const,
      format: 'Q4_K_M',
      enabled: true,
      blockedReason: null,
      calibration: 'none' as const,
      typicalSeconds: 95,
    },
    {
      method: 'gguf',
      label: 'GGUF',
      output: 'file' as const,
      format: 'Q8_0',
      enabled: true,
      blockedReason: null,
      calibration: 'optional' as const,
      typicalSeconds: 600,
    },
    {
      method: 'awq',
      label: 'AWQ',
      output: 'folder' as const,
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
      label: 'AWQ',
      output: 'folder' as const,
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
  isFolder: false,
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
  isFolder: false,
  createdAt: '2026-11-26T11:45:00Z',
};

const HISTORY_RUN_ONE = {
  id: '10101010-1010-4010-8010-101010101010',
  jobId: '77777777-7777-4777-8777-777777777777',
  sourceModel: 'Qwen/Qwen3-0.6B',
  method: 'gguf',
  format: 'Q8_0',
  engine: 'llama.cpp',
  calibrationDataset: 'wikitext-2-raw-v1',
  recipeHash: '3fa9c2abcdef1234567890abcdefc210',
  machineId: '00000000-0000-0000-0000-000000000001',
  status: 'succeeded' as const,
  errorCode: null,
  message: null,
  createdAt: '2026-11-26T12:00:00Z',
  durationSeconds: 72,
  artifactId: ARTIFACT_TWO.id,
};

const HISTORY_RUN_TWO = {
  id: '20202020-2020-4020-8020-202020202020',
  jobId: '88888888-8888-4888-8888-888888888888',
  sourceModel: 'meta-llama/Llama-3.2-1B-Instruct',
  method: 'gguf',
  format: 'IQ4_XS',
  engine: 'llama.cpp',
  calibrationDataset: null,
  recipeHash: '99887766554433221100ffeeddccbbaa',
  machineId: '00000000-0000-0000-0000-000000000001',
  status: 'failed' as const,
  errorCode: 'quantization_failed',
  message: 'llama-quantize exited with code 2',
  createdAt: '2026-11-26T09:00:00Z',
  durationSeconds: 12,
  artifactId: null,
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
    if (url === '/api/lab/machines') {
      return jsonResponse(MACHINES_FIXTURE);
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
    if (url.startsWith('/api/lab/quantizations?')) {
      return jsonResponse({ items: [], total: 0 });
    }
    if (url.startsWith('/api/lab/artifacts')) {
      return jsonResponse({ items: [], total: 0 });
    }
    return jsonResponse({ detail: { code: 'not_found', message: `Unmocked ${url}` } }, 404);
  });
}

function renderQuantizationPage(withSwitch = false, initialEntries: string[] = ['/quantization']) {
  return render(
    <I18nProvider>
      <MemoryRouter initialEntries={initialEntries}>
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

  it('defaults engine to llama.cpp even when managed appears first, renders machine and method selects, and shows blocked format cards with untranslated blockedReason', async () => {
    setupFetchMock(fetchMock);

    renderQuantizationPage();

    const modelSelect = await screen.findByLabelText(/Modello sorgente/i);
    const modelOptions = within(modelSelect).getAllByRole('option');
    expect(modelOptions.map((o) => (o as HTMLOptionElement).value)).toEqual([
      'meta-llama/Llama-3.2-1B-Instruct',
      'Qwen/Qwen3-0.6B',
    ]);
    expect(within(modelSelect).queryByText(/Qwen2\.5-0\.5B-Instruct/)).not.toBeInTheDocument();

    const engineSelect = screen.getByLabelText(/Motore/i) as HTMLSelectElement;
    expect(engineSelect.value).toBe('llama.cpp');

    const machineSelect = screen.getByLabelText(/Macchina/i) as HTMLSelectElement;
    expect(machineSelect).toBeEnabled();
    expect(machineSelect.value).toBe('00000000-0000-0000-0000-000000000001');

    const enabledRadio = await screen.findByRole('radio', { name: /Q4_K_M/i });
    expect(enabledRadio).toBeEnabled();

    const methodSelect = screen.getByLabelText(/Metodo/i) as HTMLSelectElement;
    expect(methodSelect.value).toBe('gguf');

    const blockedRadio = screen.getByRole('radio', { name: /IQ4_XS/i });
    expect(blockedRadio).toBeDisabled();
    expect(screen.getByText('Needs a calibration dataset')).toBeInTheDocument();
  });

  it('falls back to disabled local machine option when /api/lab/machines is unavailable', async () => {
    setupFetchMock(fetchMock, {
      '/api/lab/machines': () =>
        jsonResponse({ detail: { code: 'not_found', message: 'Not implemented' } }, 404),
    });

    renderQuantizationPage();

    const machineSelect = (await screen.findByLabelText(/Macchina/i)) as HTMLSelectElement;
    expect(machineSelect).toBeDisabled();
    expect(within(machineSelect).getByRole('option', { name: /Questa macchina \(locale\)/i })).toBeInTheDocument();
  });

  it('keeps calibration dataset input disabled with hint when calibration is none and validates required calibration before POST', async () => {
    const user = userEvent.setup();
    setupFetchMock(fetchMock, {
      '/api/lab/machines': () =>
        jsonResponse({ detail: { code: 'not_found', message: 'Not implemented' } }, 404),
      '/api/lab/quantizations': () => jsonResponse(JOB_FIXTURE, 202),
    });

    renderQuantizationPage();

    // Default selected option is gguf Q4_K_M (calibration: none) -> input visible but disabled
    expect(await screen.findByRole('radio', { name: /Q4_K_M/i })).toBeChecked();
    const disabledCalibration = screen.getByLabelText(/Dataset di calibrazione/i);
    expect(disabledCalibration).toBeDisabled();
    expect(screen.getByText(/Usato da imatrix, AWQ e GPTQ/i)).toBeInTheDocument();

    // Select Q8_0 (calibration: optional) -> input becomes enabled
    await user.click(screen.getByRole('radio', { name: /Q8_0/i }));
    expect(screen.getByLabelText(/Dataset di calibrazione/i)).toBeEnabled();

    // Switch engine to vllm where awq INT4 is enabled and calibration: required
    await user.selectOptions(screen.getByLabelText(/Motore/i), 'vllm');
    expect(await screen.findByRole('radio', { name: /INT4/i })).toBeEnabled();

    const calibrationInput = screen.getByLabelText(/Dataset di calibrazione/i);
    expect(calibrationInput).toBeEnabled();

    // Submit empty -> validation blocks POST
    await user.click(screen.getByRole('button', { name: /Avvia quantizzazione/i }));
    expect(await screen.findByText(/Inserisci il dataset di calibrazione/i)).toBeInTheDocument();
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

  it('handles queued, running, cancelled, completed live job states and cancels active jobs with CSRF', async () => {
    const user = userEvent.setup();
    setupFetchMock(fetchMock, {
      '/api/lab/quantizations': [
        () => jsonResponse(JOB_FIXTURE, 202),
        () => jsonResponse({ ...JOB_FIXTURE, id: '66666666-6666-4666-8666-666666666666' }, 202),
      ],
      [`/api/lab/jobs/${JOB_FIXTURE.id}/cancel`]: () =>
        jsonResponse({ ...JOB_FIXTURE, status: 'cancelled' }, 202),
      '/api/lab/artifacts?limit=20&offset=0': [
        () => jsonResponse({ items: [], total: 0 }, 200),
        () => jsonResponse({ items: [ARTIFACT_ONE], total: 1 }, 200),
      ],
    });

    renderQuantizationPage();
    expect(await screen.findByRole('radio', { name: /Q4_K_M/i })).toBeChecked();

    // Start first job -> queued state with Cancel job button
    await user.click(screen.getByRole('button', { name: /Avvia quantizzazione/i }));
    await waitFor(() => expect(MockEventSource.instances).toHaveLength(1));
    const source1 = MockEventSource.instances[0]!;

    act(() => {
      source1.emit('status', JSON.stringify({ status: 'queued', progress: 0, message: null }));
    });
    expect(screen.getByText(/In attesa di un worker libero/i)).toBeInTheDocument();

    // Click Cancel job -> sends POST /api/lab/jobs/{id}/cancel
    await user.click(screen.getByRole('button', { name: /Annulla job/i }));
    await waitFor(() => {
      const cancelCall = fetchMock.mock.calls.find(
        ([url]) => url === `/api/lab/jobs/${JOB_FIXTURE.id}/cancel`,
      );
      expect(cancelCall).toBeDefined();
      expect(cancelCall![1]!.method).toBe('POST');
    });

    act(() => {
      source1.emit(
        'error',
        JSON.stringify({ status: 'failed', code: 'job_cancelled', message: 'Cancelled by user' }),
      );
    });
    expect(screen.getByText(/Annullato da te/i)).toBeInTheDocument();

    // Click Run again -> starts a new job
    await user.click(screen.getByRole('button', { name: /Esegui di nuovo/i }));
    await waitFor(() => expect(MockEventSource.instances).toHaveLength(2));
    const source2 = MockEventSource.instances[1]!;

    act(() => {
      source2.emit(
        'status',
        JSON.stringify({ status: 'running', progress: 55, message: 'Quantizzazione pesi' }),
      );
      source2.emit('log', JSON.stringify({ seq: 0, line: 'convert_hf_to_gguf: loading' }));
      source2.emit('log', JSON.stringify({ seq: 1, line: 'llama-quantize: Q4_K_M pass' }));
    });

    expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '55');
    expect(screen.getByText('convert_hf_to_gguf: loading')).toBeInTheDocument();
    expect(screen.getByText('llama-quantize: Q4_K_M pass')).toBeInTheDocument();

    act(() => {
      source2.emit(
        'done',
        JSON.stringify({ status: 'succeeded', progress: 100, message: 'Completato' }),
      );
    });

    expect(screen.getByText(/Artefatto pronto/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Vedi in Artefatti/i })).toBeInTheDocument();
    expect(source2.close).toHaveBeenCalledTimes(1);

    const artifactsSection = screen.getByRole('region', { name: /Artefatti/i });
    expect(
      await within(artifactsSection).findByText(/meta-llama\/Llama-3\.2-1B-Instruct/),
    ).toBeInTheDocument();
  });

  it('shows failed job message, Open full log toggle, Retry button, and 404/422/503 submit errors', async () => {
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
        () => jsonResponse({ ...JOB_FIXTURE, id: '66666666-6666-4666-8666-666666666666' }, 202),
      ],
    });

    renderQuantizationPage();
    expect(await screen.findByRole('radio', { name: /Q4_K_M/i })).toBeChecked();

    // 422 recipe_invalid
    await user.click(screen.getByRole('button', { name: /Avvia quantizzazione/i }));
    const alert422 = await screen.findByRole('alert');
    expect(alert422).toHaveTextContent('recipe_invalid');
    expect(alert422).toHaveTextContent('Calibration missing; GPU arch too old.');

    // 404 source_not_downloaded
    await user.click(screen.getByRole('button', { name: /Avvia quantizzazione/i }));
    const alert404 = await screen.findByRole('alert');
    expect(alert404).toHaveTextContent('source_not_downloaded');

    // 503 lab_database_unavailable
    await user.click(screen.getByRole('button', { name: /Avvia quantizzazione/i }));
    const alert503 = await screen.findByRole('alert');
    expect(alert503).toHaveTextContent('lab_database_unavailable');

    // 202 then SSE job failure with logs
    await user.click(screen.getByRole('button', { name: /Avvia quantizzazione/i }));
    await waitFor(() => expect(MockEventSource.instances).toHaveLength(1));
    const source = MockEventSource.instances[0]!;
    act(() => {
      source.emit('log', JSON.stringify({ seq: 0, line: 'llama-quantize: error line 42' }));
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
    expect(jobAlert).toHaveTextContent('Conversion crashed at step 3.');
    expect(screen.getByText(/Quantizzazione non riuscita/i)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Apri log completo/i }));
    expect(screen.getByText('llama-quantize: error line 42')).toBeInTheDocument();

    // Retry button re-submits the recipe
    await user.click(screen.getByRole('button', { name: /Riprova/i }));
    await waitFor(() => expect(MockEventSource.instances).toHaveLength(2));
  });

  it('paginates artifacts, copies full SHA-256, and handles 503 retry', async () => {
    const user = userEvent.setup();
    const writeTextMock = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: { writeText: writeTextMock },
    });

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

    const artifactsRegion = screen.getByRole('region', { name: /Artefatti/i });
    const alert = await within(artifactsRegion).findByRole('alert');
    expect(alert).toHaveTextContent('lab_database_unavailable');
    await user.click(within(alert).getByRole('button', { name: 'Riprova' }));

    expect(
      await within(artifactsRegion).findByText(/meta-llama\/Llama-3\.2-1B-Instruct/),
    ).toBeInTheDocument();
    expect(within(artifactsRegion).getByText('1–1 di 25')).toBeInTheDocument();

    // Copy hash button copies full sha256
    await user.click(within(artifactsRegion).getByRole('button', { name: /Copia hash/i }));
    expect(writeTextMock).toHaveBeenCalledWith(ARTIFACT_ONE.sha256);

    // Next page
    await user.click(within(artifactsRegion).getByRole('button', { name: 'Successivo' }));
    expect(await within(artifactsRegion).findByText(/Qwen\/Qwen3-0\.6B/)).toBeInTheDocument();

    // Previous page
    await user.click(within(artifactsRegion).getByRole('button', { name: 'Precedente' }));
    expect(
      await within(artifactsRegion).findByText(/meta-llama\/Llama-3\.2-1B-Instruct/),
    ).toBeInTheDocument();

    // Language switch to EN
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(screen.getByRole('heading', { name: 'Quantization' })).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/\b(Suite|Fit)\b/);
  });

  it('lists history runs, expands a row to replay full log stream, paginates, and persists hide/show state in localStorage', async () => {
    const user = userEvent.setup();
    setupFetchMock(fetchMock, {
      '/api/lab/quantizations?limit=10&offset=0': () =>
        jsonResponse({ items: [HISTORY_RUN_ONE], total: 15 }, 200),
      '/api/lab/quantizations?limit=10&offset=10': () =>
        jsonResponse({ items: [HISTORY_RUN_TWO], total: 15 }, 200),
    });

    const first = renderQuantizationPage();

    const historyRegion = await screen.findByRole('region', { name: /Cronologia/i });
    const togglePanelBtn = within(historyRegion).getByRole('button', { name: /Nascondi/i });
    expect(togglePanelBtn).toHaveAttribute('aria-expanded', 'true');
    const controlsId = togglePanelBtn.getAttribute('aria-controls');
    expect(controlsId).toBeTruthy();

    // Row shows recipe and machine
    const rowButton = await within(historyRegion).findByRole('button', {
      name: /Qwen\/Qwen3-0\.6B.*gguf.*Q8_0/i,
    });
    expect(rowButton).toHaveAttribute('aria-expanded', 'false');

    // Expand row via keyboard/click -> shows recipeHash, calibrationDataset, artifact link, Open full log
    await user.click(rowButton);
    expect(rowButton).toHaveAttribute('aria-expanded', 'true');
    expect(within(historyRegion).getByTitle(HISTORY_RUN_ONE.recipeHash)).toBeInTheDocument();
    expect(within(historyRegion).getByText('wikitext-2-raw-v1')).toBeInTheDocument();
    expect(within(historyRegion).getByRole('link', { name: /Vedi artefatto/i })).toBeInTheDocument();

    // Open full log replays GET /api/lab/jobs/{jobId}/stream
    await user.click(within(historyRegion).getByRole('button', { name: /Apri log completo/i }));
    await waitFor(() => expect(MockEventSource.instances).toHaveLength(1));
    const logSource = MockEventSource.instances[0]!;
    expect(logSource.url).toBe(`/api/lab/jobs/${HISTORY_RUN_ONE.jobId}/stream`);

    act(() => {
      logSource.emit('log', JSON.stringify({ seq: 0, line: '00:31 llama-quantize Q8_0' }));
      logSource.emit(
        'done',
        JSON.stringify({ status: 'succeeded', progress: 100, message: 'Done' }),
      );
    });
    expect(within(historyRegion).getByText('00:31 llama-quantize Q8_0')).toBeInTheDocument();

    // History pagination -> Next page
    expect(within(historyRegion).getByText('1–1 di 15')).toBeInTheDocument();
    await user.click(within(historyRegion).getByRole('button', { name: 'Successivo' }));
    expect(
      await within(historyRegion).findByRole('button', {
        name: /meta-llama\/Llama-3\.2-1B-Instruct.*IQ4_XS/i,
      }),
    ).toBeInTheDocument();

    // Hide history panel and verify persisted across remount
    await user.click(togglePanelBtn);
    expect(togglePanelBtn).toHaveAttribute('aria-expanded', 'false');
    first.unmount();

    renderQuantizationPage();
    const remountedHistory = await screen.findByRole('region', { name: /Cronologia/i });
    const showBtn = within(remountedHistory).getByRole('button', { name: /Mostra/i });
    expect(showBtn).toHaveAttribute('aria-expanded', 'false');
  });

  it('shows empty states (no downloaded folders, no artifacts, empty history) and redirects on 401', async () => {
    setupFetchMock(fetchMock, {
      '/api/lab/models/downloads?limit=100&offset=0': () =>
        jsonResponse({ items: [DOWNLOADS_FIXTURE.items[1]], total: 1 }, 200),
    });

    const first = renderQuantizationPage();
    expect(await screen.findByText(/Nessun modello scaricato al momento/i)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Vai a Modelli/i })).toHaveAttribute('href', '/setup');
    expect(await screen.findByText(/Nessun file quantizzato al momento/i)).toBeInTheDocument();
    expect(await screen.findByText(/La cronologia è vuota/i)).toBeInTheDocument();
    first.unmount();

    setupFetchMock(fetchMock, {
      '/api/lab/models/downloads?limit=100&offset=0': () =>
        jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in' } }, 401),
    });
    renderQuantizationPage();
    expect(await screen.findByText('Login page')).toBeInTheDocument();
  });

  it('updates the live job panel heading from "Job in corso" to "Ultimo job" once a job finishes (P2.9 second pass)', async () => {
    const user = userEvent.setup();
    setupFetchMock(fetchMock, {
      '/api/lab/quantizations': [
        () => jsonResponse(JOB_FIXTURE, 202),
        () => jsonResponse({ ...JOB_FIXTURE, id: '66666666-6666-4666-8666-666666666666' }, 202),
        () => jsonResponse({ ...JOB_FIXTURE, id: '77777777-7777-4777-8777-777777777777' }, 202),
      ],
      [`/api/lab/jobs/${JOB_FIXTURE.id}/cancel`]: () =>
        jsonResponse({ ...JOB_FIXTURE, status: 'cancelled' }, 202),
    });

    renderQuantizationPage(true);
    expect(await screen.findByRole('radio', { name: /Q4_K_M/i })).toBeChecked();

    // Idle state must not say "Job in corso"
    expect(screen.queryByRole('heading', { name: 'Job in corso' })).not.toBeInTheDocument();

    // Job 1: queued -> running -> succeeded
    await user.click(screen.getByRole('button', { name: /Avvia quantizzazione/i }));
    await waitFor(() => expect(MockEventSource.instances).toHaveLength(1));
    const source1 = MockEventSource.instances[0]!;

    act(() => {
      source1.emit('status', JSON.stringify({ status: 'queued', progress: 0, message: null }));
    });
    expect(screen.getByRole('heading', { name: 'Job in corso' })).toBeInTheDocument();

    act(() => {
      source1.emit('status', JSON.stringify({ status: 'running', progress: 40, message: 'Working' }));
    });
    expect(screen.getByRole('heading', { name: 'Job in corso' })).toBeInTheDocument();

    act(() => {
      source1.emit('done', JSON.stringify({ status: 'succeeded', progress: 100, message: 'Done' }));
    });
    expect(screen.getByRole('heading', { name: 'Ultimo job' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Job in corso' })).not.toBeInTheDocument();

    // Job 2: cancelled -> "Ultimo job"
    await user.click(screen.getByRole('button', { name: /Avvia quantizzazione/i }));
    await waitFor(() => expect(MockEventSource.instances).toHaveLength(2));
    const source2 = MockEventSource.instances[1]!;

    act(() => {
      source2.emit('status', JSON.stringify({ status: 'queued', progress: 0, message: null }));
    });
    expect(screen.getByRole('heading', { name: 'Job in corso' })).toBeInTheDocument();

    act(() => {
      source2.emit(
        'error',
        JSON.stringify({ status: 'failed', code: 'job_cancelled', message: 'Cancelled by user' }),
      );
    });
    expect(screen.getByRole('heading', { name: 'Ultimo job' })).toBeInTheDocument();

    // Job 3: failed -> "Ultimo job" (and "Last job" in EN)
    await user.click(screen.getByRole('button', { name: /Avvia quantizzazione/i }));
    await waitFor(() => expect(MockEventSource.instances).toHaveLength(3));
    const source3 = MockEventSource.instances[2]!;

    act(() => {
      source3.emit(
        'error',
        JSON.stringify({ status: 'failed', code: 'quantization_failed', message: 'Crash' }),
      );
    });
    expect(screen.getByRole('heading', { name: 'Ultimo job' })).toBeInTheDocument();

    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(screen.getByRole('heading', { name: 'Last job' })).toBeInTheDocument();
  });

  it('renders history rows with full source model, method, format, and engine without truncating the recipe text (P2.9 second pass)', async () => {
    setupFetchMock(fetchMock, {
      '/api/lab/quantizations?limit=10&offset=0': () =>
        jsonResponse({ items: [HISTORY_RUN_ONE, HISTORY_RUN_TWO], total: 2 }, 200),
    });

    renderQuantizationPage();

    const historyRegion = await screen.findByRole('region', { name: /Cronologia/i });
    const rowButton = await within(historyRegion).findByRole('button', {
      name: /meta-llama\/Llama-3\.2-1B-Instruct.*gguf.*IQ4_XS.*llama\.cpp/i,
    });

    const formatToken = within(rowButton).getByText(/gguf\s+IQ4_XS/);
    expect(formatToken).not.toHaveClass('truncate');
    expect(formatToken.parentElement).not.toHaveClass('truncate');
    expect(within(rowButton).getByText(/meta-llama\/Llama-3\.2-1B-Instruct/)).not.toHaveClass(
      'truncate',
    );
    expect(within(rowButton).getByText(/llama\.cpp/)).not.toHaveClass('truncate');
  });

  it('refetches artifacts and history immediately when stream status becomes succeeded and keeps existing artifacts visible while refetching (P2.9 second pass)', async () => {
    const user = userEvent.setup();

    let resolveArtifactsRefetch!: (response: Response) => void;
    const pendingArtifactsRefetch = new Promise<Response>((resolve) => {
      resolveArtifactsRefetch = resolve;
    });
    let resolveHistoryRefetch!: (response: Response) => void;
    const pendingHistoryRefetch = new Promise<Response>((resolve) => {
      resolveHistoryRefetch = resolve;
    });

    let artifactsCalls = 0;
    let historyCalls = 0;

    setupFetchMock(fetchMock, {
      '/api/lab/quantizations': () => jsonResponse(JOB_FIXTURE, 202),
      '/api/lab/artifacts?limit=20&offset=0': () => {
        artifactsCalls += 1;
        if (artifactsCalls === 1) {
          return jsonResponse({ items: [ARTIFACT_ONE], total: 1 }, 200);
        }
        return pendingArtifactsRefetch;
      },
      '/api/lab/quantizations?limit=10&offset=0': () => {
        historyCalls += 1;
        if (historyCalls === 1) {
          return jsonResponse({ items: [HISTORY_RUN_TWO], total: 1 }, 200);
        }
        return pendingHistoryRefetch;
      },
    });

    renderQuantizationPage();

    const artifactsSection = screen.getByRole('region', { name: /Artefatti/i });
    const historySection = screen.getByRole('region', { name: /Cronologia/i });

    expect(
      await within(artifactsSection).findByText(/meta-llama\/Llama-3\.2-1B-Instruct/),
    ).toBeInTheDocument();
    expect(
      await within(historySection).findByRole('button', {
        name: /meta-llama\/Llama-3\.2-1B-Instruct.*IQ4_XS/i,
      }),
    ).toBeInTheDocument();

    expect(await screen.findByRole('radio', { name: /Q4_K_M/i })).toBeChecked();
    await user.click(screen.getByRole('button', { name: /Avvia quantizzazione/i }));
    await waitFor(() => expect(MockEventSource.instances).toHaveLength(1));
    const source = MockEventSource.instances[0]!;

    // Emit final status 'succeeded' before 'done' arrives
    act(() => {
      source.emit(
        'status',
        JSON.stringify({ status: 'succeeded', progress: 100, message: 'Completato' }),
      );
    });

    // Both artifacts and history must refetch immediately when status reaches succeeded
    await waitFor(() => {
      expect(artifactsCalls).toBe(2);
      expect(historyCalls).toBe(2);
    });

    // While refetch is pending, already-loaded data remains visible and loading text is not shown
    expect(
      within(artifactsSection).getByText(/meta-llama\/Llama-3\.2-1B-Instruct/),
    ).toBeInTheDocument();
    expect(within(artifactsSection).queryByText(/Caricamento artefatti/i)).not.toBeInTheDocument();
    expect(
      within(historySection).getByRole('button', {
        name: /meta-llama\/Llama-3\.2-1B-Instruct.*IQ4_XS/i,
      }),
    ).toBeInTheDocument();
    expect(within(historySection).queryByText(/Caricamento cronologia/i)).not.toBeInTheDocument();

    // Resolve refetches -> new items appear
    resolveArtifactsRefetch(jsonResponse({ items: [ARTIFACT_TWO, ARTIFACT_ONE], total: 2 }, 200));
    resolveHistoryRefetch(jsonResponse({ items: [HISTORY_RUN_ONE, HISTORY_RUN_TWO], total: 2 }, 200));

    expect(await within(artifactsSection).findByText(/Qwen\/Qwen3-0\.6B/)).toBeInTheDocument();
    expect(
      await within(historySection).findByRole('button', {
        name: /Qwen\/Qwen3-0\.6B.*Q8_0/i,
      }),
    ).toBeInTheDocument();
  });

  it('selects the default format and updates calibration availability in the same render when options load asynchronously (P2.9c)', async () => {
    const user = userEvent.setup();
    setupFetchMock(fetchMock, {
      '/api/lab/machines': () =>
        jsonResponse({ detail: { code: 'not_found', message: 'Not implemented' } }, 404),
      '/api/lab/quantizations/options?engine=llama.cpp': async () => {
        await new Promise((resolve) => setTimeout(resolve, 15));
        return jsonResponse(OPTIONS_LLAMA_FIXTURE);
      },
      '/api/lab/quantizations/options?engine=vllm': async () => {
        await new Promise((resolve) => setTimeout(resolve, 15));
        return jsonResponse(OPTIONS_VLLM_FIXTURE);
      },
    });

    const { container } = renderQuantizationPage();
    const inconsistentCommits: string[] = [];
    const observer = new MutationObserver(() => {
      const q4 = container.querySelector<HTMLInputElement>('input[type="radio"][value="gguf::Q4_K_M"]');
      if (q4 && !q4.checked) {
        inconsistentCommits.push('Q4_K_M rendered unchecked before optionKey synced');
      }
      const int4 = container.querySelector<HTMLInputElement>('input[type="radio"][value="awq::INT4"]');
      const cal = container.querySelector<HTMLInputElement>('#quant-calibration');
      if (int4 && !int4.disabled && (!int4.checked || cal?.disabled)) {
        inconsistentCommits.push('INT4 rendered enabled before optionKey/calibration synced');
      }
    });
    observer.observe(container, { childList: true, subtree: true, attributes: true });

    try {
      const defaultRadio = await screen.findByRole('radio', { name: /Q4_K_M/i });
      expect(defaultRadio).toBeChecked();
      expect(screen.getByLabelText(/Dataset di calibrazione/i)).toBeDisabled();

      await user.selectOptions(screen.getByLabelText(/Motore/i), 'vllm');

      const vllmRadio = await screen.findByRole('radio', { name: /INT4/i });
      expect(vllmRadio).toBeEnabled();
      expect(vllmRadio).toBeChecked();
      expect(screen.getByLabelText(/Dataset di calibrazione/i)).toBeEnabled();
      expect(inconsistentCommits).toEqual([]);
    } finally {
      observer.disconnect();
    }
  });

  it('stacks Machine and Engine selects at lg width and pairs them at sm and xl widths (P2.9c)', async () => {
    setupFetchMock(fetchMock);

    renderQuantizationPage();

    const machineSelect = await screen.findByLabelText(/Macchina/i);
    const engineSelect = screen.getByLabelText(/Motore/i);
    const row = machineSelect.closest('div')?.parentElement;
    expect(row).not.toBeNull();
    expect(row).toContainElement(engineSelect);
    expect(row).toHaveClass('grid', 'sm:grid-cols-2', 'lg:grid-cols-1', 'xl:grid-cols-2');
  });

  it('shows plugin-driven method labels, updates the output line from option.output, and falls back to method when label is empty (P2.7d)', async () => {
    const user = userEvent.setup();
    setupFetchMock(fetchMock, {
      '/api/lab/machines': () =>
        jsonResponse({ detail: { code: 'not_found', message: 'Not implemented' } }, 404),
      '/api/lab/quantizations/options?engine=vllm': () =>
        jsonResponse({
          items: [
            {
              method: 'gguf',
              label: 'GGUF',
              output: 'file',
              format: 'Q4_K_M',
              enabled: true,
              blockedReason: null,
              calibration: 'none',
              typicalSeconds: 95,
            },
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
            {
              method: 'custom_m',
              label: 'Custom Quant',
              output: 'folder',
              format: 'c4',
              enabled: true,
              blockedReason: null,
              calibration: 'none',
              typicalSeconds: 200,
            },
            {
              method: 'raw_fallback',
              label: '',
              output: 'file',
              format: 'R1',
              enabled: true,
              blockedReason: null,
              calibration: 'none',
              typicalSeconds: 60,
            },
          ],
        }),
      '/api/lab/quantizations': () => jsonResponse(JOB_FIXTURE, 202),
    });

    renderQuantizationPage(true);

    expect(await screen.findByRole('radio', { name: /Q4_K_M/i })).toBeChecked();
    await user.selectOptions(screen.getByLabelText(/Motore/i), 'vllm');

    const methodSelect = (await screen.findByLabelText(/Metodo/i)) as HTMLSelectElement;
    const methodLabels = within(methodSelect)
      .getAllByRole('option')
      .map((opt) => opt.textContent);
    expect(methodLabels).toEqual(['GGUF', 'FP8', 'Custom Quant', 'raw_fallback']);

    // File output selected initially (gguf -> output: 'file')
    expect(screen.getByText('Output: un file')).toBeInTheDocument();

    // Switch to FP8 -> output: 'folder', summary uses label 'FP8'
    await user.selectOptions(methodSelect, 'fp8');
    expect(await screen.findByRole('radio', { name: /fp8/i })).toBeChecked();
    expect(screen.getByText('Output: una cartella di file')).toBeInTheDocument();
    expect(screen.getByText('fp8 gira su vllm. Metodo: FP8.')).toBeInTheDocument();

    // Switch language to EN -> output line and summary translate cleanly
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(screen.getByText('Output: a folder of files')).toBeInTheDocument();
    expect(screen.getByText('fp8 runs on vllm. Method: FP8.')).toBeInTheDocument();

    // Switch back to GGUF in EN -> Output: one file
    await user.selectOptions(screen.getByLabelText(/Method/i), 'gguf');
    expect(screen.getByText('Output: one file')).toBeInTheDocument();

    // Select FP8 again and submit -> POST still sends raw method 'fp8'
    await user.selectOptions(screen.getByLabelText(/Method/i), 'fp8');
    await user.click(screen.getByRole('button', { name: /Start quantization/i }));

    await waitFor(() => {
      const postCall = fetchMock.mock.calls.find(([url]) => url === '/api/lab/quantizations');
      expect(postCall).toBeDefined();
      const body = JSON.parse(postCall![1]!.body as string);
      expect(body).toEqual({
        sourceModel: 'meta-llama/Llama-3.2-1B-Instruct',
        method: 'fp8',
        format: 'fp8',
        engine: 'vllm',
      });
    });
  });

  it('shows blocked FP8 option with blockedReason and folder output line when engine does not support fp8 (P2.7d)', async () => {
    const user = userEvent.setup();
    setupFetchMock(fetchMock, {
      '/api/lab/quantizations/options?engine=llama.cpp&machineId=00000000-0000-0000-0000-000000000001':
        () =>
          jsonResponse({
            items: [
              ...OPTIONS_LLAMA_FIXTURE.items,
              {
                method: 'fp8',
                label: 'FP8',
                output: 'folder',
                format: 'fp8',
                enabled: false,
                blockedReason: 'The engine does not support the fp8 format.',
                calibration: 'none',
                typicalSeconds: 120,
              },
            ],
          }),
    });

    renderQuantizationPage(true);
    expect(await screen.findByRole('radio', { name: /Q4_K_M/i })).toBeChecked();

    const methodSelect = screen.getByLabelText(/Metodo/i);
    await user.selectOptions(methodSelect, 'fp8');

    const fp8Radio = await screen.findByRole('radio', { name: /fp8/i });
    expect(fp8Radio).toBeDisabled();
    expect(screen.getByText('The engine does not support the fp8 format.')).toBeInTheDocument();
    expect(screen.getByText('Bloccata')).toBeInTheDocument();
    expect(screen.getByText('Output: una cartella di file')).toBeInTheDocument();
    expect(screen.queryByText(/gira su/i)).not.toBeInTheDocument();

    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(screen.getByText('Blocked')).toBeInTheDocument();
    expect(screen.getByText('Output: a folder of files')).toBeInTheDocument();
  });

  it('renders folder artifacts with Folder pill, total size, manifest SHA-256 label, and copyable manifest hash (P2.7d)', async () => {
    const user = userEvent.setup();
    const writeTextMock = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: { writeText: writeTextMock },
    });

    const folderArtifact = {
      id: 'dddddddd-dddd-4ddd-8ddd-dddddddddddd',
      sourceModel: 'Qwen/Qwen3-0.6B',
      method: 'fp8',
      format: 'fp8',
      recipeHash: '4e8a'.padEnd(32, '0'),
      sizeBytes: 641728512,
      sha256: `${'4e8a'.padEnd(60, '0')}9c12`,
      isFolder: true,
      createdAt: '2026-11-28T09:00:00Z',
    };

    const fileArtifact = {
      id: 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',
      sourceModel: 'Qwen/Qwen3-0.6B',
      method: 'gguf',
      format: 'Q8_0',
      recipeHash: '9f2c'.padEnd(32, '0'),
      sizeBytes: 671088640,
      sha256: `${'9f2c'.padEnd(60, '0')}a41e`,
      isFolder: false,
      createdAt: '2026-11-27T09:00:00Z',
    };

    setupFetchMock(fetchMock, {
      '/api/lab/artifacts?limit=20&offset=0': () =>
        jsonResponse({ items: [folderArtifact, fileArtifact], total: 2 }, 200),
    });

    renderQuantizationPage(true);

    const artifactsRegion = screen.getByRole('region', { name: /Artefatti/i });
    expect(await within(artifactsRegion).findByText('Qwen3-0.6B-fp8')).toBeInTheDocument();
    expect(within(artifactsRegion).getByText('Qwen3-0.6B-Q8_0.gguf')).toBeInTheDocument();

    // Folder pill shown once (only for the folder artifact)
    const folderPills = within(artifactsRegion).getAllByText('Cartella');
    expect(folderPills).toHaveLength(1);

    // Manifest hash label for folder, standard SHA-256 for file, and total size
    expect(within(artifactsRegion).getByText('SHA-256 del manifest')).toBeInTheDocument();
    expect(within(artifactsRegion).getByText('SHA-256')).toBeInTheDocument();
    expect(within(artifactsRegion).getByText('612,0 MiB')).toBeInTheDocument();

    // Copy hash button on folder row copies the full manifest sha256
    const copyButtons = within(artifactsRegion).getAllByRole('button', { name: /Copia hash/i });
    await user.click(copyButtons[0]!);
    expect(writeTextMock).toHaveBeenCalledWith(folderArtifact.sha256);

    // Switch to EN -> Folder pill, Manifest SHA-256 label, Artifact column header
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(within(artifactsRegion).getAllByText('Folder')).toHaveLength(1);
    expect(within(artifactsRegion).getByText('Manifest SHA-256')).toBeInTheDocument();
    expect(within(artifactsRegion).getByText('Artifact')).toBeInTheDocument();
  });

  it('switches between Quantizzazione and Analisi layer tabs via click, keyboard arrows, and URL query (?tab=layers), and returns via Vai a Quantizzazione (P5.5 follow-up)', async () => {
    const user = userEvent.setup();
    setupFetchMock(fetchMock, {
      '/api/lab/calibration-sets?limit=20&offset=0': () => jsonResponse({ items: [], total: 0 }, 200),
      '/api/lab/layer-analyses?limit=20&offset=0': () => jsonResponse({ items: [], total: 0 }, 200),
      '/api/lab/artifacts?limit=100&offset=0': () => jsonResponse({ items: [], total: 0 }, 200),
    });

    const first = renderQuantizationPage(true);

    const tablist = screen.getByRole('tablist');
    const quantTab = within(tablist).getByRole('tab', { name: 'Quantizzazione' });
    const layersTab = within(tablist).getByRole('tab', { name: 'Analisi layer' });

    expect(quantTab).toHaveAttribute('aria-selected', 'true');
    expect(layersTab).toHaveAttribute('aria-selected', 'false');
    expect(await screen.findByRole('radio', { name: /Q4_K_M/i })).toBeChecked();

    // ArrowRight moves focus and selects Analisi layer tab
    quantTab.focus();
    await user.keyboard('{ArrowRight}');
    expect(layersTab).toHaveFocus();
    expect(layersTab).toHaveAttribute('aria-selected', 'true');
    expect(quantTab).toHaveAttribute('aria-selected', 'false');
    expect(await screen.findByRole('heading', { name: /1\. Set di calibrazione/i })).toBeInTheDocument();

    // Empty artifacts in layer analysis offers "Vai a Quantizzazione" which switches back to default tab
    const goBackLink = await screen.findByRole('link', { name: 'Vai a Quantizzazione' });
    await user.click(goBackLink);
    expect(quantTab).toHaveAttribute('aria-selected', 'true');
    expect(layersTab).toHaveAttribute('aria-selected', 'false');
    expect(await screen.findByRole('region', { name: /Artefatti/i })).toBeInTheDocument();

    // ArrowLeft wraps back to Analisi layer tab and switches language to EN
    quantTab.focus();
    await user.keyboard('{ArrowLeft}');
    expect(layersTab).toHaveFocus();
    expect(layersTab).toHaveAttribute('aria-selected', 'true');

    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(within(tablist).getByRole('tab', { name: 'Quantization' })).toBeInTheDocument();
    expect(within(tablist).getByRole('tab', { name: 'Layer analysis' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    first.unmount();
    localStorage.clear();

    // Direct navigation to /quantization?tab=layers selects Analisi layer tab immediately
    renderQuantizationPage(false, ['/quantization?tab=layers']);
    expect(screen.getByRole('tab', { name: 'Analisi layer' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    expect(await screen.findByRole('heading', { name: /1\. Set di calibrazione/i })).toBeInTheDocument();
  });
});
