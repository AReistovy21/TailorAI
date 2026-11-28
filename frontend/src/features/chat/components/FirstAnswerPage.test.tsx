import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { clearCsrfToken } from '@/lib/http';
import { FirstAnswerPage } from './FirstAnswerPage';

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

const ENGINES_FIXTURE = {
  items: [
    {
      name: 'llama.cpp',
      version: 'b4123',
      installed: true,
      memoryOverheadBytes: 1073741824,
      weightFormats: ['F16', 'Q4_K_M', 'Q8_0'],
      kvCacheTypes: ['f16', 'q8_0'],
      minGpuArch: {},
      maxTokenProbabilities: 128,
      supportsToolCalls: true,
      cudaGraphs: true,
    },
    {
      name: 'openai-compatible',
      version: '1.0',
      installed: true,
      memoryOverheadBytes: 0,
      weightFormats: ['server-defined'],
      kvCacheTypes: [],
      minGpuArch: {},
      maxTokenProbabilities: 5,
      supportsToolCalls: false,
      cudaGraphs: false,
    },
    {
      name: 'vllm-custom',
      version: '0.6.3',
      installed: false,
      memoryOverheadBytes: 2147483648,
      weightFormats: ['AWQ'],
      kvCacheTypes: ['fp16'],
      minGpuArch: { AWQ: '8.0' },
      maxTokenProbabilities: 0,
      supportsToolCalls: false,
      cudaGraphs: true,
    },
  ],
  total: 3,
};

const INSTALLED_ENGINES_FIXTURE = {
  items: [
    {
      id: 'llama-server-local',
      name: 'llama-server',
      provider: 'local' as const,
      version: 'b4123',
      supportedFormats: ['gguf'],
      apiStyle: 'llama_cpp' as const,
    },
  ],
  total: 1,
};

const SESSIONS_EMPTY_FIXTURE = {
  items: [],
  total: 0,
};

const SESSIONS_ACTIVE_FIXTURE = {
  items: [
    {
      id: '22222222-2222-4222-8222-222222222222',
      engineId: 'llama-server-local',
      baseUrl: 'http://127.0.0.1:49152/v1',
    },
  ],
  total: 1,
};

const DOWNLOADS_FIXTURE = {
  items: [
    {
      id: '33333333-3333-4333-8333-333333333333',
      modelId: 'Qwen/Qwen3-0.6B',
      fileName: 'qwen3-0.6b-Q4_K_M.gguf',
      sizeBytes: 450000000,
      kind: 'file' as const,
      sha256: 'a'.repeat(64),
      status: 'succeeded' as const,
    },
    {
      id: '44444444-4444-4444-8444-444444444444',
      modelId: 'meta-llama/Llama-3.2-3B-Instruct',
      fileName: 'llama-3.2-3b-Q4_K_M.gguf',
      sizeBytes: 2100000000,
      kind: 'file' as const,
      sha256: 'b'.repeat(64),
      status: 'succeeded' as const,
    },
  ],
  total: 2,
};

const FIT_FIXTURE = {
  verdict: 'all_gpu' as const,
  estimated: true as const,
  weightBytes: 450000000,
  kvCacheBytes: 134217728,
  overheadBytes: 1073741824,
  requiredBytes: 1657959552,
  gpuLayers: 28,
  totalLayers: 28,
  tokensPerSecond: 142.4,
  diskOk: true,
  context: 4096,
  kvBits: 16,
  reason: null,
};

function makeRequirementsFixture(modelId: string, fitStatus: 'available' | 'unknown' = 'available') {
  if (fitStatus === 'unknown') {
    return {
      modelId,
      numHiddenLayers: null,
      numKeyValueHeads: null,
      headDim: null,
      maxPositionEmbeddings: null,
      gated: false,
      license: 'apache-2.0',
      weightFiles: [
        { name: 'qwen2.5-0.5b-instruct-q4_k_m.gguf', sizeBytes: 491000000, format: 'gguf' as const },
      ],
      totalParameters: null,
      activeParameters: null,
      isMoe: false,
      numExperts: null,
      expertsPerToken: null,
      fitStatus: 'unknown' as const,
    };
  }
  return {
    modelId,
    numHiddenLayers: 28,
    numKeyValueHeads: 8,
    headDim: 64,
    maxPositionEmbeddings: 32768,
    gated: false,
    license: 'apache-2.0',
    weightFiles: [
      { name: 'qwen3-0.6b-Q4_K_M.gguf', sizeBytes: 450000000, format: 'gguf' as const },
    ],
    totalParameters: 600000000,
    activeParameters: 600000000,
    isMoe: false,
    numExperts: null,
    expertsPerToken: null,
    fitStatus: 'available' as const,
  };
}

const JOB_FIXTURE = {
  id: '55555555-5555-4555-8555-555555555555',
  kind: 'generation' as const,
  machineId: '00000000-0000-0000-0000-000000000001',
  status: 'queued' as const,
  progress: 0,
  message: null,
  createdAt: '2026-11-21T12:00:00Z',
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

type FetchHandler = (url: string, init?: RequestInit) => Response | Promise<Response>;

function setupChatFetchMock(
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
    if (url.startsWith('/api/lab/engines')) {
      return jsonResponse(ENGINES_FIXTURE);
    }
    if (url.startsWith('/api/lab/engine-manager/installed')) {
      return jsonResponse(INSTALLED_ENGINES_FIXTURE);
    }
    if (url.startsWith('/api/lab/engine-manager/sessions')) {
      return jsonResponse(SESSIONS_EMPTY_FIXTURE);
    }
    if (url.startsWith('/api/lab/models/downloads')) {
      return jsonResponse(DOWNLOADS_FIXTURE);
    }
    if (url.startsWith('/api/lab/catalog/requirements')) {
      const query = new URLSearchParams(url.split('?')[1] ?? '');
      return jsonResponse(makeRequirementsFixture(query.get('modelId') ?? 'Qwen/Qwen3-0.6B'));
    }
    if (url.startsWith('/api/lab/fit')) {
      return jsonResponse(FIT_FIXTURE);
    }
    return jsonResponse({ detail: { code: 'not_found', message: `Unmocked ${url}` } }, 404);
  });
}

function renderFirstAnswerPage() {
  return render(
    <MemoryRouter initialEntries={['/first-answer']}>
      <Routes>
        <Route path="/first-answer" element={<FirstAnswerPage />} />
        <Route path="/setup" element={<div>Setup page</div>} />
        <Route path="/machines" element={<div>Machines page</div>} />
        <Route path="/login" element={<div>Login page</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('FirstAnswerPage (P1.18)', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    MockEventSource.instances = [];
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
    vi.stubGlobal('EventSource', MockEventSource);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('loads engines, downloads, sessions, and fit estimate, then streams tokens and shows measured vs estimated tok/s', async () => {
    const user = userEvent.setup();
    let capturedGenerateCsrf: string | null = null;
    let capturedGenerateBody: unknown = null;

    setupChatFetchMock(fetchMock, {
      '/api/lab/generate': async (_url, init) => {
        capturedGenerateCsrf = new Headers(init?.headers).get('X-CSRF-Token');
        capturedGenerateBody = JSON.parse(String(init?.body ?? '{}'));
        return jsonResponse(JOB_FIXTURE, 202);
      },
    });

    renderFirstAnswerPage();

    expect(await screen.findByRole('heading', { name: 'Prima risposta' })).toBeInTheDocument();

    const engineSelect = await screen.findByLabelText('Motore di inferenza');
    expect(engineSelect).toHaveValue('llama.cpp');

    const modelSelect = await screen.findByLabelText('Modello scaricato');
    expect(modelSelect).toHaveValue('Qwen/Qwen3-0.6B/qwen3-0.6b-Q4_K_M.gguf');

    const metricsRegion = screen.getByRole('region', {
      name: 'Confronto velocità stimata e misurata',
    });
    expect(await within(metricsRegion).findByText(/142,4\s+tok\/s/)).toBeInTheDocument();
    expect(within(metricsRegion).getByText('Stimato')).toBeInTheDocument();

    await user.type(screen.getByLabelText('Prompt'), 'Spiega la quantizzazione in due frasi.');
    await user.click(screen.getByRole('button', { name: 'Invia prompt' }));

    await waitFor(() => {
      expect(capturedGenerateBody).toEqual({
        engine: 'llama.cpp',
        modelFile: 'Qwen/Qwen3-0.6B/qwen3-0.6b-Q4_K_M.gguf',
        prompt: 'Spiega la quantizzazione in due frasi.',
        maxTokens: 256,
        context: 4096,
        promptFormat: 'chat',
      });
    });

    expect(capturedGenerateCsrf).toBe('test-csrf-token');
    expect(MockEventSource.instances).toHaveLength(1);
    const stream = MockEventSource.instances[0]!;
    expect(stream.url).toBe(`/api/lab/jobs/${JOB_FIXTURE.id}/stream`);
    expect(stream.init).toEqual({ withCredentials: true });

    act(() => {
      stream.emit(
        'status',
        JSON.stringify({ status: 'running', progress: 35, message: 'Generazione in corso' }),
      );
      stream.emit('log', JSON.stringify({ seq: 0, line: JSON.stringify({ text: 'Ciao ' }) }));
      stream.emit('log', JSON.stringify({ seq: 1, line: JSON.stringify({ text: 'mondo!' }) }));
    });

    expect(screen.getByText(/Ciao mondo!/)).toBeInTheDocument();

    act(() => {
      stream.emit(
        'log',
        JSON.stringify({
          seq: 2,
          line: JSON.stringify({
            done: { tokens: 12, tokensPerSecond: 138.4, calibrated: true },
          }),
        }),
      );
      stream.emit(
        'done',
        JSON.stringify({ status: 'succeeded', progress: 100, message: 'Completato' }),
      );
    });

    expect(await within(metricsRegion).findByText(/138,4\s+tok\/s/)).toBeInTheDocument();
    expect(within(metricsRegion).getByText('Misurato')).toBeInTheDocument();
    expect(within(metricsRegion).getByText('Banda VRAM ricalibrata')).toBeInTheDocument();
    expect(within(metricsRegion).getByText(/12\s+token/i)).toBeInTheDocument();
    expect(stream.close).toHaveBeenCalled();
  });

  it('uses modelName text input for server-defined engines and manages active sessions', async () => {
    const user = userEvent.setup();
    let capturedGenerateBody: unknown = null;
    let deletedSessionUrl: string | null = null;
    let deletedSessionCsrf: string | null = null;

    setupChatFetchMock(fetchMock, {
      '/api/lab/engine-manager/sessions': async () => jsonResponse(SESSIONS_ACTIVE_FIXTURE),
      [`/api/lab/engine-manager/sessions/${SESSIONS_ACTIVE_FIXTURE.items[0]!.id}`]: async (
        url,
        init,
      ) => {
        if (init?.method === 'DELETE') {
          deletedSessionUrl = url;
          deletedSessionCsrf = new Headers(init.headers).get('X-CSRF-Token');
          return new Response(null, { status: 204 });
        }
        return jsonResponse({}, 404);
      },
      '/api/lab/generate': async (_url, init) => {
        capturedGenerateBody = JSON.parse(String(init?.body ?? '{}'));
        return jsonResponse(JOB_FIXTURE, 202);
      },
    });

    renderFirstAnswerPage();

    const engineSelect = await screen.findByLabelText('Motore di inferenza');
    await user.selectOptions(engineSelect, 'openai-compatible');

    expect(screen.queryByLabelText('Modello scaricato')).not.toBeInTheDocument();
    const modelNameInput = screen.getByLabelText('Nome modello servito');
    await user.type(modelNameInput, 'llama3.2:latest');
    await user.type(screen.getByLabelText('Prompt'), 'Ciao!');
    await user.click(screen.getByRole('button', { name: 'Invia prompt' }));

    await waitFor(() => {
      expect(capturedGenerateBody).toEqual({
        engine: 'openai-compatible',
        modelName: 'llama3.2:latest',
        prompt: 'Ciao!',
        maxTokens: 256,
        context: 4096,
        promptFormat: 'chat',
      });
    });

    expect(screen.getByText('http://127.0.0.1:49152/v1')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Ferma sessione' }));

    await waitFor(() => {
      expect(deletedSessionUrl).toBe(
        `/api/lab/engine-manager/sessions/${SESSIONS_ACTIVE_FIXTURE.items[0]!.id}`,
      );
      expect(deletedSessionCsrf).toBe('test-csrf-token');
    });
  });

  it('cancels an active generation job with CSRF and preserves partial streamed tokens', async () => {
    const user = userEvent.setup();
    let cancelCsrf: string | null = null;

    setupChatFetchMock(fetchMock, {
      '/api/lab/generate': async () => jsonResponse(JOB_FIXTURE, 202),
      [`/api/lab/jobs/${JOB_FIXTURE.id}/cancel`]: async (_url, init) => {
        cancelCsrf = new Headers(init?.headers).get('X-CSRF-Token');
        return jsonResponse({ ...JOB_FIXTURE, status: 'cancelled' }, 202);
      },
    });

    renderFirstAnswerPage();

    await screen.findByLabelText('Motore di inferenza');
    await user.type(screen.getByLabelText('Prompt'), 'Scrivi un racconto.');
    await user.click(screen.getByRole('button', { name: 'Invia prompt' }));

    await waitFor(() => {
      expect(MockEventSource.instances).toHaveLength(1);
    });

    const stream = MockEventSource.instances[0]!;
    act(() => {
      stream.emit('status', JSON.stringify({ status: 'running', progress: 10, message: null }));
      stream.emit('log', JSON.stringify({ seq: 0, line: JSON.stringify({ text: 'Parziale ' }) }));
    });

    expect(screen.getByText(/Parziale/)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Annulla generazione' }));

    await waitFor(() => {
      expect(cancelCsrf).toBe('test-csrf-token');
    });

    act(() => {
      stream.emit(
        'error',
        JSON.stringify({ status: 'failed', code: 'job_cancelled', message: 'Cancelled' }),
      );
    });

    expect(await screen.findByText(/Generazione annullata/i)).toBeInTheDocument();
    expect(screen.getByText(/Parziale/)).toBeInTheDocument();
    expect(stream.close).toHaveBeenCalled();
  });

  it('shows loading state and empty states when no engines or no downloaded models exist', async () => {
    let resolveEngines!: (res: Response) => void;
    const pendingEngines = new Promise<Response>((resolve) => {
      resolveEngines = resolve;
    });

    setupChatFetchMock(fetchMock, {
      '/api/lab/engines': () => pendingEngines,
      '/api/lab/models/downloads?limit=100&offset=0': () =>
        jsonResponse({ items: [], total: 0 }, 200),
    });

    renderFirstAnswerPage();

    expect(screen.getByText(/Caricamento configurazione/i)).toBeInTheDocument();

    resolveEngines(jsonResponse({ items: [], total: 0 }, 200));

    expect(await screen.findByText(/Nessun motore disponibile/i)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Macchine/i })).toHaveAttribute('href', '/machines');

    // Now test engines present (llama.cpp) but no downloaded models
    clearCsrfToken();
    setupChatFetchMock(fetchMock, {
      '/api/lab/engines': () =>
        jsonResponse({
          items: [ENGINES_FIXTURE.items[0]!],
          total: 1,
        }),
      '/api/lab/models/downloads?limit=100&offset=0': () =>
        jsonResponse({ items: [], total: 0 }, 200),
    });

    renderFirstAnswerPage();

    expect(await screen.findByText(/Nessun modello scaricato/i)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Setup/i })).toHaveAttribute('href', '/setup');
  });

  it('handles 401 redirect, 403 permission and csrf_invalid retry, 404, 409, 422, and SSE engine errors', async () => {
    const user = userEvent.setup();
    const csrfQueue = [
      jsonResponse({ csrfToken: 'stale-csrf' }),
      jsonResponse({ csrfToken: 'fresh-csrf' }),
    ];

    setupChatFetchMock(fetchMock, {
      '/api/auth/csrf': () => csrfQueue.shift() ?? jsonResponse({ csrfToken: 'fresh-csrf' }),
      '/api/lab/generate': [
        async () =>
          jsonResponse(
            { detail: { code: 'csrf_invalid', message: 'Invalid CSRF token' } },
            403,
          ),
        async () =>
          jsonResponse(
            { detail: { code: 'generation_running', message: 'Already running' } },
            409,
          ),
        async () =>
          jsonResponse(
            { detail: { code: 'model_file_not_found', message: 'Missing file' } },
            404,
          ),
        async () =>
          jsonResponse(
            { detail: [{ loc: ['body', 'prompt'], msg: 'Field required' }] },
            422,
          ),
        async () =>
          jsonResponse({ detail: { code: 'forbidden', message: 'Forbidden' } }, 403),
        async () => jsonResponse(JOB_FIXTURE, 202),
      ],
    });

    renderFirstAnswerPage();
    await screen.findByLabelText('Motore di inferenza');

    await user.type(screen.getByLabelText('Prompt'), 'Test errori');

    // 1st submit: 403 csrf_invalid retries with fresh token and hits 409 generation_running
    await user.click(screen.getByRole('button', { name: 'Invia prompt' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/già in corso una generazione/i);

    // 2nd submit: 404 model_file_not_found
    await user.click(screen.getByRole('button', { name: 'Invia prompt' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/file del modello.*non.*trovato/i);

    // 3rd submit: 422 validation shape
    await user.click(screen.getByRole('button', { name: 'Invia prompt' }));
    expect(await screen.findByText('Field required')).toBeInTheDocument();

    // 4th submit: 403 permission error
    await user.click(screen.getByRole('button', { name: 'Invia prompt' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/non hai i permessi/i);

    // 5th submit: 202 then SSE engine error
    await user.click(screen.getByRole('button', { name: 'Invia prompt' }));
    await waitFor(() => {
      expect(MockEventSource.instances).toHaveLength(1);
    });
    const stream = MockEventSource.instances[0]!;
    act(() => {
      stream.emit(
        'error',
        JSON.stringify({
          status: 'failed',
          code: 'generation_failed',
          message: 'Engine crashed',
        }),
      );
    });
    expect(await screen.findByRole('alert')).toHaveTextContent(/errore del motore/i);
  });

  it('redirects to /login on 401 responses', async () => {
    setupChatFetchMock(fetchMock, {
      '/api/lab/engines': () =>
        jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in' } }, 401),
    });

    renderFirstAnswerPage();

    expect(await screen.findByText('Login page')).toBeInTheDocument();
  });

  function downloadPage(offset: number, count: number, total: number) {
    return {
      items: Array.from({ length: count }, (_, index) => {
        const n = offset + index;
        return {
          id: `00000000-0000-4000-8000-${String(n).padStart(12, '0')}`,
          modelId: `org/model-${n}`,
          fileName: `model-${n}.gguf`,
          sizeBytes: 1000,
          kind: 'file' as const,
          sha256: 'c'.repeat(64),
          status: 'succeeded' as const,
        };
      }),
      total,
    };
  }

  function downloadCalls(mock: ReturnType<typeof vi.fn<typeof fetch>>): string[] {
    return mock.mock.calls
      .map(([input]) => (typeof input === 'string' ? input : input.toString()))
      .filter((url) => url.startsWith('/api/lab/models/downloads'));
  }

  it('loads every page of downloaded models when there are more than 100 (P1.22)', async () => {
    setupChatFetchMock(fetchMock, {
      '/api/lab/models/downloads?limit=100&offset=0': () =>
        jsonResponse(downloadPage(0, 100, 150)),
      '/api/lab/models/downloads?limit=100&offset=100': () =>
        jsonResponse(downloadPage(100, 50, 150)),
    });

    renderFirstAnswerPage();

    const select = await screen.findByLabelText(/Modello scaricato/i);
    expect(within(select).getAllByRole('option')).toHaveLength(150);
    expect(downloadCalls(fetchMock)).toEqual([
      '/api/lab/models/downloads?limit=100&offset=0',
      '/api/lab/models/downloads?limit=100&offset=100',
    ]);
    expect(screen.queryByText(/Mostrati \d+ di \d+/)).not.toBeInTheDocument();
  });

  it('stops at 500 downloaded models and tells the user the list is cut (P1.22)', async () => {
    const overrides: Record<string, FetchHandler> = {};
    for (let offset = 0; offset < 800; offset += 100) {
      overrides[`/api/lab/models/downloads?limit=100&offset=${offset}`] = () =>
        jsonResponse(downloadPage(offset, 100, 800));
    }
    setupChatFetchMock(fetchMock, overrides);

    renderFirstAnswerPage();

    const select = await screen.findByLabelText(/Modello scaricato/i);
    expect(within(select).getAllByRole('option')).toHaveLength(500);
    expect(downloadCalls(fetchMock)).toHaveLength(5);
    expect(screen.getByText(/Mostrati 500 di 800 modelli scaricati/i)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /lista completa/i })).toHaveAttribute(
      'href',
      '/machines',
    );
  });

  it('offers files to file engines and folders to folder engines, sending org/name for a folder (P1.25)', async () => {
    const user = userEvent.setup();
    let capturedGenerateBody: unknown = null;
    const transformers = {
      ...ENGINES_FIXTURE.items[0]!,
      name: 'transformers',
      version: '4.57',
      weightFormats: ['safetensors'],
    };
    const folder = {
      id: '66666666-6666-4666-8666-666666666666',
      modelId: 'Qwen/Qwen3-0.6B',
      fileName: '',
      kind: 'folder' as const,
      sizeBytes: 1503400000,
      sha256: 'e'.repeat(64),
      status: 'succeeded' as const,
    };
    setupChatFetchMock(fetchMock, {
      '/api/lab/engines': () =>
        jsonResponse({ items: [ENGINES_FIXTURE.items[0]!, transformers], total: 2 }),
      '/api/lab/models/downloads?limit=100&offset=0': () =>
        jsonResponse({ items: [DOWNLOADS_FIXTURE.items[0]!, folder], total: 2 }),
      '/api/lab/generate': async (_url, init) => {
        capturedGenerateBody = JSON.parse(String(init?.body ?? '{}'));
        return jsonResponse(JOB_FIXTURE, 202);
      },
    });

    renderFirstAnswerPage();

    const modelSelect = await screen.findByLabelText('Modello scaricato');
    expect(within(modelSelect).getAllByRole('option').map((option) => option.getAttribute('value')))
      .toEqual(['Qwen/Qwen3-0.6B/qwen3-0.6b-Q4_K_M.gguf']);

    await user.selectOptions(screen.getByLabelText('Motore di inferenza'), 'transformers');

    const folderSelect = screen.getByLabelText('Modello scaricato');
    const options = within(folderSelect).getAllByRole('option');
    expect(options.map((option) => option.getAttribute('value'))).toEqual(['Qwen/Qwen3-0.6B']);
    expect(options[0]).toHaveTextContent(/cartella/i);
    expect(folderSelect).toHaveValue('Qwen/Qwen3-0.6B');

    await user.type(screen.getByLabelText('Prompt'), 'Ciao');
    await user.click(screen.getByRole('button', { name: 'Invia prompt' }));

    await waitFor(() => {
      expect(capturedGenerateBody).toEqual({
        engine: 'transformers',
        modelFile: 'Qwen/Qwen3-0.6B',
        prompt: 'Ciao',
        maxTokens: 256,
        context: 4096,
        promptFormat: 'chat',
      });
    });
  });

  it('says no downloaded model fits the engine when only the other kind exists (P1.25)', async () => {
    const user = userEvent.setup();
    setupChatFetchMock(fetchMock, {
      '/api/lab/engines': () =>
        jsonResponse({
          items: [
            ENGINES_FIXTURE.items[0]!,
            { ...ENGINES_FIXTURE.items[0]!, name: 'transformers', weightFormats: ['safetensors'] },
          ],
          total: 2,
        }),
    });

    renderFirstAnswerPage();
    await screen.findByLabelText('Modello scaricato');
    await user.selectOptions(screen.getByLabelText('Motore di inferenza'), 'transformers');

    expect(screen.queryByLabelText('Modello scaricato')).not.toBeInTheDocument();
    expect(screen.getByText(/Nessuna cartella modello scaricata/i)).toBeInTheDocument();
  });

  it('offers each installed engine only the downloaded files it can load in the session panel (P1.25)', async () => {
    const user = userEvent.setup();
    let capturedSessionBody: unknown = null;
    const safetensorsFile = {
      id: '77777777-7777-4777-8777-777777777777',
      modelId: 'Org/Small',
      fileName: 'model.safetensors',
      kind: 'file' as const,
      sizeBytes: 1000,
      sha256: 'd'.repeat(64),
      status: 'succeeded' as const,
    };
    const folder = { ...safetensorsFile, id: '88888888-8888-4888-8888-888888888888', fileName: '', kind: 'folder' as const };
    const installed = (id: string, supportedFormats: string[]) => ({
      ...INSTALLED_ENGINES_FIXTURE.items[0]!,
      id,
      name: id,
      supportedFormats,
    });
    setupChatFetchMock(fetchMock, {
      '/api/lab/engine-manager/installed': () =>
        jsonResponse({
          items: [
            INSTALLED_ENGINES_FIXTURE.items[0]!,
            installed('st-server', ['safetensors']),
            installed('awq-server', ['awq']),
          ],
          total: 3,
        }),
      '/api/lab/models/downloads?limit=100&offset=0': () =>
        jsonResponse({ items: [DOWNLOADS_FIXTURE.items[0]!, safetensorsFile, folder], total: 3 }),
      '/api/lab/engine-manager/sessions': async (_url, init) => {
        if (init?.method === 'POST') {
          capturedSessionBody = JSON.parse(String(init.body ?? '{}'));
          return jsonResponse({ ...JOB_FIXTURE, kind: 'engine_start' }, 202);
        }
        return jsonResponse(SESSIONS_EMPTY_FIXTURE);
      },
    });

    renderFirstAnswerPage();

    const sessionModel = await screen.findByLabelText('Modello della sessione');
    const values = () =>
      within(screen.getByLabelText('Modello della sessione'))
        .getAllByRole('option')
        .map((option) => option.getAttribute('value'));
    expect(sessionModel).toBeInTheDocument();
    expect(values()).toEqual(['Qwen/Qwen3-0.6B/qwen3-0.6b-Q4_K_M.gguf']);

    await user.selectOptions(screen.getByLabelText('Motore installato'), 'st-server');
    expect(values()).toEqual(['Org/Small/model.safetensors']);

    await user.selectOptions(screen.getByLabelText('Motore installato'), 'awq-server');
    expect(screen.queryByLabelText('Modello della sessione')).not.toBeInTheDocument();
    expect(screen.getByText(/Nessun file scaricato adatto a questo motore/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Avvia sessione' })).toBeDisabled();

    await user.selectOptions(screen.getByLabelText('Motore installato'), 'st-server');
    await user.click(screen.getByRole('button', { name: 'Avvia sessione' }));
    await waitFor(() => {
      expect(capturedSessionBody).toEqual({
        engineId: 'st-server',
        modelFile: 'Org/Small/model.safetensors',
      });
    });
  });

  it('hides served model name input for managed engine and sends neither modelName nor modelFile (P1.26 F2)', async () => {
    const user = userEvent.setup();
    let capturedGenerateBody: Record<string, unknown> | null = null;
    const managedEngine = {
      ...ENGINES_FIXTURE.items[1]!,
      name: 'managed',
      version: 'unversioned',
      weightFormats: ['server-defined'],
    };

    setupChatFetchMock(fetchMock, {
      '/api/lab/engines': () =>
        jsonResponse({
          items: [ENGINES_FIXTURE.items[0]!, ENGINES_FIXTURE.items[1]!, managedEngine],
          total: 3,
        }),
      '/api/lab/engine-manager/sessions': () => jsonResponse(SESSIONS_ACTIVE_FIXTURE),
      '/api/lab/generate': async (_url, init) => {
        capturedGenerateBody = JSON.parse(String(init?.body ?? '{}')) as Record<string, unknown>;
        return jsonResponse(JOB_FIXTURE, 202);
      },
    });

    renderFirstAnswerPage();

    const engineSelect = await screen.findByLabelText('Motore di inferenza');

    // openai-compatible still shows Nome modello servito
    await user.selectOptions(engineSelect, 'openai-compatible');
    expect(screen.getByLabelText('Nome modello servito')).toBeInTheDocument();

    // managed hides Nome modello servito and sends neither modelName nor modelFile
    await user.selectOptions(engineSelect, 'managed');
    expect(screen.queryByLabelText('Nome modello servito')).not.toBeInTheDocument();
    expect(screen.queryByLabelText('Modello scaricato')).not.toBeInTheDocument();

    await user.type(screen.getByLabelText('Prompt'), 'Ciao managed!');
    await user.click(screen.getByRole('button', { name: 'Invia prompt' }));

    await waitFor(() => {
      expect(capturedGenerateBody).toEqual({
        engine: 'managed',
        prompt: 'Ciao managed!',
        maxTokens: 256,
        context: 4096,
        promptFormat: 'chat',
      });
    });
    expect(capturedGenerateBody).not.toHaveProperty('modelName');
    expect(capturedGenerateBody).not.toHaveProperty('modelFile');
  });

  it('defaults promptFormat to chat with help text and sends raw when toggled (P1.26 F4)', async () => {
    const user = userEvent.setup();
    let capturedGenerateBody: unknown = null;

    setupChatFetchMock(fetchMock, {
      '/api/lab/generate': async (_url, init) => {
        capturedGenerateBody = JSON.parse(String(init?.body ?? '{}'));
        return jsonResponse(JOB_FIXTURE, 202);
      },
    });

    renderFirstAnswerPage();
    await screen.findByLabelText('Motore di inferenza');

    const chatRadio = screen.getByRole('radio', { name: /Chat \(usa il template del modello\)/i });
    const rawRadio = screen.getByRole('radio', { name: /Testo grezzo \(continua il testo\)/i });
    expect(chatRadio).toBeChecked();
    expect(rawRadio).not.toBeChecked();
    expect(
      screen.getByText('Chat va bene per i modelli Instruct; Testo grezzo per i modelli base.'),
    ).toBeInTheDocument();

    await user.click(rawRadio);
    expect(rawRadio).toBeChecked();

    await user.type(screen.getByLabelText('Prompt'), 'C era una volta');
    await user.click(screen.getByRole('button', { name: 'Invia prompt' }));

    await waitFor(() => {
      expect(capturedGenerateBody).toEqual({
        engine: 'llama.cpp',
        modelFile: 'Qwen/Qwen3-0.6B/qwen3-0.6b-Q4_K_M.gguf',
        prompt: 'C era una volta',
        maxTokens: 256,
        context: 4096,
        promptFormat: 'raw',
      });
    });
  });

  it('shows empty_answer warning state and hint when done has warning "empty_answer" (P1.26 F4)', async () => {
    const user = userEvent.setup();

    setupChatFetchMock(fetchMock, {
      '/api/lab/generate': async () => jsonResponse(JOB_FIXTURE, 202),
    });

    renderFirstAnswerPage();
    await screen.findByLabelText('Motore di inferenza');
    await user.type(screen.getByLabelText('Prompt'), 'Dimmi qualcosa');
    await user.click(screen.getByRole('button', { name: 'Invia prompt' }));

    await waitFor(() => {
      expect(MockEventSource.instances).toHaveLength(1);
    });
    const stream = MockEventSource.instances[0]!;

    act(() => {
      stream.emit(
        'log',
        JSON.stringify({
          seq: 0,
          line: JSON.stringify({
            done: {
              tokens: 0,
              tokensPerSecond: null,
              calibrated: false,
              warning: 'empty_answer',
              extraFutureKey: 'ignored',
            },
          }),
        }),
      );
      stream.emit(
        'done',
        JSON.stringify({ status: 'succeeded', progress: 100, message: 'Completato' }),
      );
    });

    expect(await screen.findByText('Il modello non ha generato testo.')).toBeInTheDocument();
    expect(
      screen.getByText(
        'Se è un modello Instruct usa il formato Chat; se è un modello base usa Testo grezzo.',
      ),
    ).toBeInTheDocument();
    expect(screen.queryByText('Completato')).not.toBeInTheDocument();
  });

  it('keeps "Caricamento del modello in corso…" state alive while progress is 0 on cold load (P1.26 F6)', async () => {
    const user = userEvent.setup();

    setupChatFetchMock(fetchMock, {
      '/api/lab/generate': async () => jsonResponse(JOB_FIXTURE, 202),
    });

    renderFirstAnswerPage();
    await screen.findByLabelText('Motore di inferenza');
    await user.type(screen.getByLabelText('Prompt'), 'Cold load prompt');
    await user.click(screen.getByRole('button', { name: 'Invia prompt' }));

    await waitFor(() => {
      expect(MockEventSource.instances).toHaveLength(1);
    });
    const stream = MockEventSource.instances[0]!;

    expect(screen.getByText(/Caricamento del modello in corso…/i)).toBeInTheDocument();

    act(() => {
      stream.emit('status', JSON.stringify({ status: 'running', progress: 0, message: null }));
    });

    expect(screen.getByText(/Caricamento del modello in corso…/i)).toBeInTheDocument();
    expect(stream.close).not.toHaveBeenCalled();

    act(() => {
      stream.emit('log', JSON.stringify({ seq: 0, line: JSON.stringify({ text: 'Pronto!' }) }));
    });

    expect(await screen.findByText('Pronto!')).toBeInTheDocument();
  });

  it('skips /api/lab/fit and shows config.json notice when model fitStatus is unknown, while still allowing generation (P1.27 N1)', async () => {
    const user = userEvent.setup();
    let fitCalls = 0;
    let capturedGenerateBody: unknown = null;

    const unknownDownload = {
      id: '99999999-9999-4999-8999-999999999999',
      modelId: 'Qwen/Qwen2.5-0.5B-Instruct-GGUF',
      fileName: 'qwen2.5-0.5b-instruct-q4_k_m.gguf',
      kind: 'file' as const,
      sizeBytes: 491000000,
      sha256: 'f'.repeat(64),
      status: 'succeeded' as const,
    };

    setupChatFetchMock(fetchMock, {
      '/api/lab/models/downloads?limit=100&offset=0': () =>
        jsonResponse({ items: [unknownDownload], total: 1 }),
      '/api/lab/catalog/requirements?modelId=Qwen%2FQwen2.5-0.5B-Instruct-GGUF': () =>
        jsonResponse(makeRequirementsFixture('Qwen/Qwen2.5-0.5B-Instruct-GGUF', 'unknown')),
      '/api/lab/fit?modelId=Qwen%2FQwen2.5-0.5B-Instruct-GGUF&weightFile=qwen2.5-0.5b-instruct-q4_k_m.gguf&context=4096':
        () => {
          fitCalls += 1;
          return jsonResponse(
            { detail: { code: 'invalid_model_config', message: 'No config.json' } },
            422,
          );
        },
      '/api/lab/fit?modelId=Qwen%2FQwen2.5-0.5B-Instruct-GGUF&weightFile=qwen2.5-0.5b-instruct-q4_k_m.gguf&context=8192':
        () => {
          fitCalls += 1;
          return jsonResponse(
            { detail: { code: 'invalid_model_config', message: 'No config.json' } },
            422,
          );
        },
      '/api/lab/generate': async (_url, init) => {
        capturedGenerateBody = JSON.parse(String(init?.body ?? '{}'));
        return jsonResponse(JOB_FIXTURE, 202);
      },
    });

    renderFirstAnswerPage();

    expect(
      await screen.findByText('Stima non disponibile: il repository non ha config.json.'),
    ).toBeInTheDocument();
    expect(
      screen.queryByText('Configurazione del modello non valida per il calcolo della stima.'),
    ).not.toBeInTheDocument();
    expect(fitCalls).toBe(0);

    const contextInput = screen.getByLabelText('Finestra di contesto');
    await user.clear(contextInput);
    await user.type(contextInput, '8192');
    await user.type(screen.getByLabelText('Prompt'), 'Ciao!');
    await user.click(screen.getByRole('button', { name: 'Invia prompt' }));

    await waitFor(() => {
      expect(capturedGenerateBody).toEqual({
        engine: 'llama.cpp',
        modelFile: 'Qwen/Qwen2.5-0.5B-Instruct-GGUF/qwen2.5-0.5b-instruct-q4_k_m.gguf',
        prompt: 'Ciao!',
        maxTokens: 256,
        context: 8192,
        promptFormat: 'chat',
      });
    });
    expect(fitCalls).toBe(0);
  });

  it('clears previous fit estimate when switching to an unknown-fit model and caches requirements per modelId (P1.27 N1)', async () => {
    const user = userEvent.setup();
    let fitCalls = 0;
    let availableReqCalls = 0;
    let unknownReqCalls = 0;

    const unknownDownload = {
      id: '99999999-9999-4999-8999-999999999999',
      modelId: 'Qwen/Qwen2.5-0.5B-Instruct-GGUF',
      fileName: 'qwen2.5-0.5b-instruct-q4_k_m.gguf',
      kind: 'file' as const,
      sizeBytes: 491000000,
      sha256: 'f'.repeat(64),
      status: 'succeeded' as const,
    };

    setupChatFetchMock(fetchMock, {
      '/api/lab/models/downloads?limit=100&offset=0': () =>
        jsonResponse({ items: [DOWNLOADS_FIXTURE.items[0]!, unknownDownload], total: 2 }),
      '/api/lab/catalog/requirements?modelId=Qwen%2FQwen3-0.6B': () => {
        availableReqCalls += 1;
        return jsonResponse(makeRequirementsFixture('Qwen/Qwen3-0.6B', 'available'));
      },
      '/api/lab/catalog/requirements?modelId=Qwen%2FQwen2.5-0.5B-Instruct-GGUF': () => {
        unknownReqCalls += 1;
        return jsonResponse(makeRequirementsFixture('Qwen/Qwen2.5-0.5B-Instruct-GGUF', 'unknown'));
      },
      '/api/lab/fit?modelId=Qwen%2FQwen3-0.6B&weightFile=qwen3-0.6b-Q4_K_M.gguf&context=4096':
        () => {
          fitCalls += 1;
          return jsonResponse(FIT_FIXTURE);
        },
      '/api/lab/fit?modelId=Qwen%2FQwen2.5-0.5B-Instruct-GGUF&weightFile=qwen2.5-0.5b-instruct-q4_k_m.gguf&context=4096':
        () => {
          fitCalls += 1;
          return jsonResponse(
            { detail: { code: 'invalid_model_config', message: 'No config.json' } },
            422,
          );
        },
    });

    renderFirstAnswerPage();

    expect(await screen.findByText('Tutto su GPU')).toBeInTheDocument();
    expect(fitCalls).toBe(1);
    expect(availableReqCalls).toBe(1);

    await user.selectOptions(
      screen.getByLabelText('Modello scaricato'),
      'Qwen/Qwen2.5-0.5B-Instruct-GGUF/qwen2.5-0.5b-instruct-q4_k_m.gguf',
    );

    expect(
      await screen.findByText('Stima non disponibile: il repository non ha config.json.'),
    ).toBeInTheDocument();
    expect(screen.queryByText('Tutto su GPU')).not.toBeInTheDocument();
    expect(fitCalls).toBe(1);
    expect(unknownReqCalls).toBe(1);

    await user.selectOptions(
      screen.getByLabelText('Modello scaricato'),
      'Qwen/Qwen3-0.6B/qwen3-0.6b-Q4_K_M.gguf',
    );

    expect(await screen.findByText('Tutto su GPU')).toBeInTheDocument();
    expect(availableReqCalls).toBe(1);
    expect(fitCalls).toBe(2);
  });

  it('shows mapped error without calling /api/lab/fit when requirements returns 422 invalid_model_config (P1.27 N1)', async () => {
    let fitCalls = 0;

    setupChatFetchMock(fetchMock, {
      '/api/lab/catalog/requirements?modelId=Qwen%2FQwen3-0.6B': () =>
        jsonResponse(
          { detail: { code: 'invalid_model_config', message: 'Missing config.json' } },
          422,
        ),
      '/api/lab/fit?modelId=Qwen%2FQwen3-0.6B&weightFile=qwen3-0.6b-Q4_K_M.gguf&context=4096':
        () => {
          fitCalls += 1;
          return jsonResponse(FIT_FIXTURE);
        },
    });

    renderFirstAnswerPage();

    expect(
      await screen.findByText('Configurazione del modello non valida per il calcolo della stima.'),
    ).toBeInTheDocument();
    expect(
      screen.queryByText('Stima non disponibile: il repository non ha config.json.'),
    ).not.toBeInTheDocument();
    expect(fitCalls).toBe(0);
  });
});
