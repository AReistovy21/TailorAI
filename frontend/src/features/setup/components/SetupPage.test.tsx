import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { clearCsrfToken } from '@/lib/http';
import { SetupPage } from './SetupPage';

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

const FAMILIES_FIXTURE = {
  items: [
    { id: 'llm', label: 'LLM' },
    { id: 'bert', label: 'BERT' },
    { id: 'embedding', label: 'Embedding' },
    { id: 'mdl', label: 'MDL' },
  ],
  total: 4,
};

const RUNNABLE_LLM_FIXTURE = {
  items: [
    {
      id: 'Qwen/Qwen3-0.6B',
      family: 'llm',
      downloads: 420000,
      likes: 1200,
      gated: false,
      license: 'apache-2.0',
      lastModified: '2026-10-15T10:00:00Z',
      weightFile: 'qwen3-0.6b-Q4_K_M.gguf',
      fit: {
        verdict: 'all_gpu',
        estimated: true,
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
      },
    },
    {
      id: 'meta-llama/Llama-3.2-3B-Instruct',
      family: 'llm',
      downloads: 910000,
      likes: 3400,
      gated: true,
      license: 'llama3.2',
      lastModified: '2026-10-10T10:00:00Z',
      weightFile: 'llama-3.2-3b-Q4_K_M.gguf',
      fit: {
        verdict: 'hybrid',
        estimated: true,
        weightBytes: 2100000000,
        kvCacheBytes: 268435456,
        overheadBytes: 1073741824,
        requiredBytes: 3442177280,
        gpuLayers: 18,
        totalLayers: 28,
        tokensPerSecond: 18.6,
        diskOk: true,
        context: 4096,
        kvBits: 16,
        reason: null,
      },
    },
  ],
  total: 2,
  scanned: 10,
  skipped: 2,
};

const RUNNABLE_MDL_FIXTURE = {
  items: [
    {
      id: 'convaiinnovations/laya',
      family: 'mdl',
      downloads: 15000,
      likes: 210,
      gated: false,
      license: 'apache-2.0',
      lastModified: '2026-09-01T08:30:00Z',
      weightFile: null,
      fit: {
        verdict: 'all_gpu',
        estimated: true,
        weightBytes: 790000000,
        kvCacheBytes: 67108864,
        overheadBytes: 1073741824,
        requiredBytes: 1930840064,
        gpuLayers: 28,
        totalLayers: 28,
        tokensPerSecond: 190.2,
        diskOk: true,
        context: 4096,
        kvBits: 16,
        reason: null,
      },
    },
  ],
  total: 1,
  scanned: 3,
  skipped: 0,
};

const CATALOG_MODELS_FIXTURE = {
  items: [
    {
      id: 'mistralai/Mistral-7B-Instruct-v0.3',
      family: 'llm',
      downloads: 1500000,
      likes: 4100,
      gated: true,
      license: 'apache-2.0',
      lastModified: '2026-08-20T12:00:00Z',
    },
  ],
  total: 1,
};

const REQUIREMENTS_FIXTURE = {
  modelId: 'Qwen/Qwen3-0.6B',
  numHiddenLayers: 28,
  numKeyValueHeads: 8,
  headDim: 128,
  maxPositionEmbeddings: 32768,
  gated: false,
  license: 'apache-2.0',
  weightFiles: [
    { name: 'qwen3-0.6b-Q4_K_M.gguf', sizeBytes: 450000000, format: 'gguf' },
    { name: 'qwen3-0.6b-Q8_0.gguf', sizeBytes: 780000000, format: 'gguf' },
    { name: 'model.safetensors', sizeBytes: 1503300328, format: 'safetensors' },
  ],
  totalParameters: 751650164,
  activeParameters: 751650164,
  isMoe: false,
  numExperts: null,
  expertsPerToken: null,
  fitStatus: 'available' as const,
};

const FIT_Q8_FIXTURE = {
  verdict: 'hybrid',
  estimated: true,
  weightBytes: 780000000,
  kvCacheBytes: 268435456,
  overheadBytes: 1073741824,
  requiredBytes: 2122177280,
  gpuLayers: 22,
  totalLayers: 28,
  tokensPerSecond: 64.2,
  diskOk: true,
  context: 8192,
  kvBits: 8,
  reason: null,
};

const DOWNLOAD_JOB_ID = '550e8400-e29b-41d4-a716-446655440000';
const LOCAL_MACHINE_ID = '00000000-0000-0000-0000-000000000001';

const DOWNLOAD_JOB_READ = {
  id: DOWNLOAD_JOB_ID,
  kind: 'model_download',
  machineId: LOCAL_MACHINE_ID,
  status: 'queued',
  progress: 0,
  message: 'In coda',
  createdAt: '2026-11-21T16:00:00Z',
};

const DOWNLOAD_RESULT_READ = {
  id: DOWNLOAD_JOB_ID,
  modelId: 'Qwen/Qwen3-0.6B',
  fileName: 'qwen3-0.6b-Q4_K_M.gguf',
  kind: 'file',
  sizeBytes: 450000000,
  sha256: 'a'.repeat(64),
  status: 'succeeded',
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
  handlers: Array<[string | ((url: string, init?: RequestInit) => boolean), FetchHandler]>,
) {
  fetchMock.mockImplementation(async (input, init) => {
    const url = typeof input === 'string' ? input : input.toString();
    for (const [matcher, handler] of handlers) {
      const matched = typeof matcher === 'string' ? url === matcher : matcher(url, init);
      if (matched) {
        return handler(url, init);
      }
    }
    return jsonResponse({ detail: { code: 'not_found', message: `Unmocked ${url}` } }, 404);
  });
}

function renderSetupPage() {
  return render(
    <MemoryRouter initialEntries={['/setup']}>
      <Routes>
        <Route path="/setup" element={<SetupPage />} />
        <Route path="/login" element={<div>Login page</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('SetupPage (P1.16)', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    MockEventSource.instances = [];
    vi.stubGlobal('EventSource', MockEventSource);
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('loads families, shows first-start runnable models with "stimato" fit, and switches family to MDL', async () => {
    const user = userEvent.setup();

    setupFetchMock(fetchMock, [
      ['/api/lab/catalog/families', () => jsonResponse(FAMILIES_FIXTURE)],
      [
        (url) => url.startsWith('/api/lab/first-start/models') && url.includes('family=llm'),
        () => jsonResponse(RUNNABLE_LLM_FIXTURE),
      ],
      [
        (url) => url.startsWith('/api/lab/first-start/models') && url.includes('family=mdl'),
        () => jsonResponse(RUNNABLE_MDL_FIXTURE),
      ],
    ]);

    renderSetupPage();

    expect(screen.getByRole('heading', { name: 'Setup' })).toBeInTheDocument();

    // Family picker renders all 4 families
    expect(await screen.findByRole('button', { name: /LLM/ })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /BERT/ })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Embedding/ })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /MDL/ })).toBeInTheDocument();

    // First-start models for LLM load automatically
    expect(await screen.findByText('Qwen/Qwen3-0.6B')).toBeInTheDocument();
    expect(screen.getByText('meta-llama/Llama-3.2-3B-Instruct')).toBeInTheDocument();

    // Fit values must be explicitly labelled as "stimato" (estimated)
    expect(screen.getAllByText(/stimato/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Tutto su GPU/i)).toBeInTheDocument();
    expect(screen.getByText(/Ibrido/i)).toBeInTheDocument();

    // Gated model displays HF_TOKEN notice
    expect(screen.getAllByText(/HF_TOKEN/).length).toBeGreaterThan(0);

    // Scan summary from P01.8
    expect(screen.getByText(/10 esaminati/i)).toBeInTheDocument();

    // Never use forbidden words Fit or Suite
    expect(document.body.textContent).not.toMatch(/\b(Suite|Fit)\b/);

    // Switch family to MDL
    await user.click(screen.getByRole('button', { name: /MDL/ }));
    expect(await screen.findByText('convaiinnovations/laya')).toBeInTheDocument();
  });

  it('supports switching to full catalog mode with search query and gated filter', async () => {
    const user = userEvent.setup();
    const seenUrls: string[] = [];

    setupFetchMock(fetchMock, [
      ['/api/lab/catalog/families', () => jsonResponse(FAMILIES_FIXTURE)],
      [
        (url) => url.startsWith('/api/lab/first-start/models'),
        () => jsonResponse(RUNNABLE_LLM_FIXTURE),
      ],
      [
        (url) => url.startsWith('/api/lab/catalog/models'),
        (url) => {
          seenUrls.push(url);
          return jsonResponse(CATALOG_MODELS_FIXTURE);
        },
      ],
    ]);

    renderSetupPage();
    expect(await screen.findByText('Qwen/Qwen3-0.6B')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Catalogo completo' }));
    expect(await screen.findByText('mistralai/Mistral-7B-Instruct-v0.3')).toBeInTheDocument();

    const searchInput = screen.getByLabelText('Cerca modello');
    await user.type(searchInput, 'Mistral');

    const gatedSelect = screen.getByLabelText('Filtro accesso');
    await user.selectOptions(gatedSelect, 'true');

    await user.click(screen.getByRole('button', { name: 'Cerca' }));

    await waitFor(() => {
      const lastUrl = seenUrls[seenUrls.length - 1] ?? '';
      expect(lastUrl).toContain('family=llm');
      expect(lastUrl).toContain('q=Mistral');
      expect(lastUrl).toContain('gated=true');
    });
  });

  it('fetches model requirements and recalculates estimated fit when changing weight file, context, or kvBits', async () => {
    const user = userEvent.setup();
    const fitUrls: string[] = [];

    setupFetchMock(fetchMock, [
      ['/api/lab/catalog/families', () => jsonResponse(FAMILIES_FIXTURE)],
      [
        (url) => url.startsWith('/api/lab/first-start/models'),
        () => jsonResponse(RUNNABLE_LLM_FIXTURE),
      ],
      [
        (url) => url.startsWith('/api/lab/catalog/requirements'),
        () => jsonResponse(REQUIREMENTS_FIXTURE),
      ],
      [
        (url) => url.startsWith('/api/lab/fit'),
        (url) => {
          fitUrls.push(url);
          if (url.includes('weightFile=qwen3-0.6b-Q8_0.gguf')) {
            return jsonResponse(FIT_Q8_FIXTURE);
          }
          return jsonResponse(RUNNABLE_LLM_FIXTURE.items[0].fit);
        },
      ],
    ]);

    renderSetupPage();

    const qwenCard = (await screen.findByText('Qwen/Qwen3-0.6B')).closest('article');
    expect(qwenCard).not.toBeNull();
    await user.click(within(qwenCard!).getByRole('button', { name: /Dettagli e download/i }));

    // Requirements panel opens with layers, KV heads, and weight file options
    const inspector = await screen.findByRole('region', { name: /Requisiti e download/i });
    expect(within(inspector).getByText('qwen3-0.6b-Q8_0.gguf')).toBeInTheDocument();
    expect(within(inspector).getByText(/28 layer/i)).toBeInTheDocument();

    // Change weight file, context, and kvBits -> calls GET /api/lab/fit
    const weightSelect = within(inspector).getByLabelText('File pesi');
    await user.selectOptions(weightSelect, 'qwen3-0.6b-Q8_0.gguf');

    const contextInput = within(inspector).getByLabelText('Contesto (token)');
    await user.clear(contextInput);
    await user.type(contextInput, '8192');

    const kvBitsSelect = within(inspector).getByLabelText('Precisione cache KV');
    await user.selectOptions(kvBitsSelect, '8');

    await user.click(within(inspector).getByRole('button', { name: 'Aggiorna stima' }));

    await waitFor(() => {
      const lastFitUrl = fitUrls[fitUrls.length - 1] ?? '';
      expect(lastFitUrl).toContain('modelId=Qwen%2FQwen3-0.6B');
      expect(lastFitUrl).toContain('weightFile=qwen3-0.6b-Q8_0.gguf');
      expect(lastFitUrl).toContain('context=8192');
      expect(lastFitUrl).toContain('kvBits=8');
    });

    expect(await within(inspector).findByText(/22 \/ 28/)).toBeInTheDocument();
    expect(within(inspector).getByText(/64,2 tok\/s/i)).toBeInTheDocument();
    expect(within(inspector).getAllByText(/stimato/i).length).toBeGreaterThan(0);
  });

  it('starts a model download with CSRF token, streams SSE progress and logs, and fetches SHA-256 on completion', async () => {
    const user = userEvent.setup();
    let downloadHeaders: Headers | undefined;
    let downloadBody: unknown;

    setupFetchMock(fetchMock, [
      ['/api/auth/csrf', () => jsonResponse({ csrfToken: 'setup-csrf-token' })],
      ['/api/lab/catalog/families', () => jsonResponse(FAMILIES_FIXTURE)],
      [
        (url) => url.startsWith('/api/lab/first-start/models'),
        () => jsonResponse(RUNNABLE_LLM_FIXTURE),
      ],
      [
        (url) => url.startsWith('/api/lab/catalog/requirements'),
        () => jsonResponse(REQUIREMENTS_FIXTURE),
      ],
      [
        (url) => url.startsWith('/api/lab/fit'),
        () => jsonResponse(RUNNABLE_LLM_FIXTURE.items[0].fit),
      ],
      [
        (url, init) => url === '/api/lab/models/downloads' && init?.method === 'POST',
        (_url, init) => {
          downloadHeaders = new Headers(init?.headers);
          downloadBody = typeof init?.body === 'string' ? JSON.parse(init.body) : null;
          return jsonResponse(DOWNLOAD_JOB_READ, 202);
        },
      ],
      [`/api/lab/models/downloads/${DOWNLOAD_JOB_ID}`, () => jsonResponse(DOWNLOAD_RESULT_READ)],
    ]);

    renderSetupPage();

    const qwenCard = (await screen.findByText('Qwen/Qwen3-0.6B')).closest('article');
    await user.click(within(qwenCard!).getByRole('button', { name: /Dettagli e download/i }));

    const inspector = await screen.findByRole('region', { name: /Requisiti e download/i });
    await user.click(within(inspector).getByRole('button', { name: 'Scarica modello' }));

    await waitFor(() => {
      expect(downloadHeaders?.get('X-CSRF-Token')).toBe('setup-csrf-token');
      expect(downloadBody).toEqual({
        modelId: 'Qwen/Qwen3-0.6B',
        fileName: 'qwen3-0.6b-Q4_K_M.gguf',
      });
    });

    expect(MockEventSource.instances).toHaveLength(1);
    expect(MockEventSource.instances[0].url).toBe(`/api/lab/jobs/${DOWNLOAD_JOB_ID}/stream`);
    expect(MockEventSource.instances[0].init).toEqual({ withCredentials: true });

    const stream = MockEventSource.instances[0];
    act(() => {
      stream.emit(
        'status',
        JSON.stringify({ status: 'running', progress: 55, message: 'Scaricamento in corso' }),
      );
      stream.emit('log', JSON.stringify({ seq: 0, line: 'Connessione a Hugging Face Hub' }));
    });

    expect(await screen.findByText('55%')).toBeInTheDocument();
    expect(screen.getByText('Connessione a Hugging Face Hub')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Annulla download' })).toBeInTheDocument();

    act(() => {
      stream.emit(
        'done',
        JSON.stringify({ status: 'succeeded', progress: 100, message: 'Completato' }),
      );
    });

    expect(await screen.findByText('a'.repeat(64))).toBeInTheDocument();
    expect(stream.close).toHaveBeenCalledTimes(1);
  });

  it('cancels an active download job with CSRF token and handles job_cancelled stream event', async () => {
    const user = userEvent.setup();
    let cancelHeaders: Headers | undefined;

    setupFetchMock(fetchMock, [
      ['/api/auth/csrf', () => jsonResponse({ csrfToken: 'cancel-csrf-token' })],
      ['/api/lab/catalog/families', () => jsonResponse(FAMILIES_FIXTURE)],
      [
        (url) => url.startsWith('/api/lab/first-start/models'),
        () => jsonResponse(RUNNABLE_LLM_FIXTURE),
      ],
      [
        (url) => url.startsWith('/api/lab/catalog/requirements'),
        () => jsonResponse(REQUIREMENTS_FIXTURE),
      ],
      [
        (url) => url.startsWith('/api/lab/fit'),
        () => jsonResponse(RUNNABLE_LLM_FIXTURE.items[0].fit),
      ],
      [
        (url, init) => url === '/api/lab/models/downloads' && init?.method === 'POST',
        () => jsonResponse(DOWNLOAD_JOB_READ, 202),
      ],
      [
        (url, init) => url === `/api/lab/jobs/${DOWNLOAD_JOB_ID}/cancel` && init?.method === 'POST',
        (_url, init) => {
          cancelHeaders = new Headers(init?.headers);
          return jsonResponse({ ...DOWNLOAD_JOB_READ, status: 'cancelled' }, 202);
        },
      ],
    ]);

    renderSetupPage();

    const qwenCard = (await screen.findByText('Qwen/Qwen3-0.6B')).closest('article');
    await user.click(within(qwenCard!).getByRole('button', { name: /Dettagli e download/i }));

    const inspector = await screen.findByRole('region', { name: /Requisiti e download/i });
    await user.click(within(inspector).getByRole('button', { name: 'Scarica modello' }));

    const cancelButton = await screen.findByRole('button', { name: 'Annulla download' });
    await user.click(cancelButton);

    await waitFor(() => {
      expect(cancelHeaders?.get('X-CSRF-Token')).toBe('cancel-csrf-token');
    });

    act(() => {
      MockEventSource.instances[0].emit(
        'error',
        JSON.stringify({ status: 'failed', code: 'job_cancelled', message: 'The job was cancelled' }),
      );
    });

    expect(await screen.findByText('Download annullato')).toBeInTheDocument();
    expect(
      screen.getByText(/nessun file parziale è stato conservato/i),
    ).toBeInTheDocument();
  });

  it('renders empty state, 502 hub_access_denied HF_TOKEN error, 403 error, and redirects to /login on 401', async () => {
    const user = userEvent.setup();

    // 1. Empty runnable models state
    setupFetchMock(fetchMock, [
      ['/api/lab/catalog/families', () => jsonResponse(FAMILIES_FIXTURE)],
      [
        (url) => url.startsWith('/api/lab/first-start/models'),
        () => jsonResponse({ items: [], total: 0, scanned: 5, skipped: 1 }),
      ],
    ]);

    const firstRender = renderSetupPage();
    expect(await screen.findByText(/Nessun modello compatibile trovato/i)).toBeInTheDocument();
    firstRender.unmount();

    // 2. 502 hub_access_denied on requirements -> explicit HF_TOKEN guidance
    setupFetchMock(fetchMock, [
      ['/api/lab/catalog/families', () => jsonResponse(FAMILIES_FIXTURE)],
      [
        (url) => url.startsWith('/api/lab/first-start/models'),
        () => jsonResponse(RUNNABLE_LLM_FIXTURE),
      ],
      [
        (url) => url.startsWith('/api/lab/catalog/requirements'),
        () =>
          jsonResponse(
            { detail: { code: 'hub_access_denied', message: 'Gated repository' } },
            502,
          ),
      ],
      [
        (url) => url.startsWith('/api/lab/fit'),
        () =>
          jsonResponse(
            { detail: { code: 'hub_access_denied', message: 'Gated repository' } },
            502,
          ),
      ],
    ]);

    const secondRender = renderSetupPage();
    const gatedCard = (await screen.findByText('meta-llama/Llama-3.2-3B-Instruct')).closest(
      'article',
    );
    await user.click(within(gatedCard!).getByRole('button', { name: /Dettagli e download/i }));

    expect(await screen.findByRole('alert')).toHaveTextContent(/HF_TOKEN/);
    secondRender.unmount();

    // 3. 403 forbidden error on families
    setupFetchMock(fetchMock, [
      [
        '/api/lab/catalog/families',
        () => jsonResponse({ detail: { code: 'forbidden', message: 'Forbidden' } }, 403),
      ],
    ]);

    const thirdRender = renderSetupPage();
    expect(await screen.findByRole('alert')).toHaveTextContent(/Non hai i permessi/i);
    thirdRender.unmount();

    // 4. 401 redirects to /login
    setupFetchMock(fetchMock, [
      [
        '/api/lab/catalog/families',
        () => jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in' } }, 401),
      ],
    ]);

    renderSetupPage();
    expect(await screen.findByText('Login page')).toBeInTheDocument();
  });

  it('displays 422 hash_unavailable and 409 download_already_running errors on download submit', async () => {
    const user = userEvent.setup();
    let downloadAttempt = 0;

    setupFetchMock(fetchMock, [
      ['/api/auth/csrf', () => jsonResponse({ csrfToken: 'err-csrf-token' })],
      ['/api/lab/catalog/families', () => jsonResponse(FAMILIES_FIXTURE)],
      [
        (url) => url.startsWith('/api/lab/first-start/models'),
        () => jsonResponse(RUNNABLE_LLM_FIXTURE),
      ],
      [
        (url) => url.startsWith('/api/lab/catalog/requirements'),
        () => jsonResponse(REQUIREMENTS_FIXTURE),
      ],
      [
        (url) => url.startsWith('/api/lab/fit'),
        () => jsonResponse(RUNNABLE_LLM_FIXTURE.items[0].fit),
      ],
      [
        (url, init) => url === '/api/lab/models/downloads' && init?.method === 'POST',
        () => {
          downloadAttempt += 1;
          if (downloadAttempt === 1) {
            return jsonResponse(
              { detail: { code: 'hash_unavailable', message: 'No SHA-256 on Hub' } },
              422,
            );
          }
          return jsonResponse(
            { detail: { code: 'download_already_running', message: 'Already running' } },
            409,
          );
        },
      ],
    ]);

    renderSetupPage();

    const qwenCard = (await screen.findByText('Qwen/Qwen3-0.6B')).closest('article');
    await user.click(within(qwenCard!).getByRole('button', { name: /Dettagli e download/i }));

    const inspector = await screen.findByRole('region', { name: /Requisiti e download/i });
    await user.click(within(inspector).getByRole('button', { name: 'Scarica modello' }));

    expect(await within(inspector).findByRole('alert')).toHaveTextContent(/SHA-256/i);

    await user.click(within(inspector).getByRole('button', { name: 'Scarica modello' }));
    expect(await within(inspector).findByRole('alert')).toHaveTextContent(/già in corso/i);
  });

  function folderFetchHandlers(
    postHandler: FetchHandler,
    requirements: unknown = REQUIREMENTS_FIXTURE,
  ): Array<[string | ((url: string, init?: RequestInit) => boolean), FetchHandler]> {
    return [
      ['/api/auth/csrf', () => jsonResponse({ csrfToken: 'folder-csrf-token' })],
      ['/api/lab/catalog/families', () => jsonResponse(FAMILIES_FIXTURE)],
      [
        (url) => url.startsWith('/api/lab/first-start/models'),
        () => jsonResponse(RUNNABLE_LLM_FIXTURE),
      ],
      [(url) => url.startsWith('/api/lab/catalog/requirements'), () => jsonResponse(requirements)],
      [
        (url) => url.startsWith('/api/lab/fit'),
        () => jsonResponse(RUNNABLE_LLM_FIXTURE.items[0].fit),
      ],
      [(url, init) => url === '/api/lab/models/downloads' && init?.method === 'POST', postHandler],
      [
        `/api/lab/models/downloads/${DOWNLOAD_JOB_ID}`,
        () =>
          jsonResponse({
            ...DOWNLOAD_RESULT_READ,
            fileName: '',
            kind: 'folder',
            sizeBytes: 1503400000,
            sha256: 'e'.repeat(64),
          }),
      ],
    ];
  }

  async function openQwenInspector(user: ReturnType<typeof userEvent.setup>) {
    const qwenCard = (await screen.findByText('Qwen/Qwen3-0.6B')).closest('article');
    await user.click(within(qwenCard!).getByRole('button', { name: /Dettagli e download/i }));
    return screen.findByRole('region', { name: /Requisiti e download/i });
  }

  it('downloads the whole model folder with kind folder, streams progress and shows the manifest hash (P1.25)', async () => {
    const user = userEvent.setup();
    let downloadBody: unknown;
    setupFetchMock(
      fetchMock,
      folderFetchHandlers((_url, init) => {
        downloadBody = typeof init?.body === 'string' ? JSON.parse(init.body) : null;
        return jsonResponse(DOWNLOAD_JOB_READ, 202);
      }),
    );

    renderSetupPage();
    const inspector = await openQwenInspector(user);
    await user.click(within(inspector).getByRole('button', { name: 'Scarica cartella' }));

    await waitFor(() => {
      expect(downloadBody).toEqual({ modelId: 'Qwen/Qwen3-0.6B', kind: 'folder' });
    });
    const stream = MockEventSource.instances[0]!;
    expect(stream.url).toBe(`/api/lab/jobs/${DOWNLOAD_JOB_ID}/stream`);

    act(() => {
      stream.emit('status', JSON.stringify({ status: 'running', progress: 40, message: null }));
    });
    expect(await screen.findByText('40%')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Annulla download' })).toBeInTheDocument();

    act(() => {
      stream.emit('done', JSON.stringify({ status: 'succeeded', progress: 100, message: null }));
    });

    expect(await screen.findByText('e'.repeat(64))).toBeInTheDocument();
    expect(screen.getByText(/Cartella scaricata e verificata/i)).toBeInTheDocument();
    expect(screen.getByText(/SHA-256 del manifest/i)).toBeInTheDocument();
  });

  it('offers no folder download when the repository has no safetensors weights (P1.25)', async () => {
    const user = userEvent.setup();
    setupFetchMock(
      fetchMock,
      folderFetchHandlers(() => jsonResponse(DOWNLOAD_JOB_READ, 202), {
        ...REQUIREMENTS_FIXTURE,
        weightFiles: REQUIREMENTS_FIXTURE.weightFiles.filter((file) => file.format === 'gguf'),
      }),
    );

    renderSetupPage();
    const inspector = await openQwenInspector(user);

    expect(within(inspector).getByRole('button', { name: 'Scarica modello' })).toBeEnabled();
    expect(within(inspector).queryByRole('button', { name: 'Scarica cartella' })).toBeNull();
  });

  it('explains a 404 weight_file_not_found on a folder as a missing config.json or safetensors (P1.25)', async () => {
    const user = userEvent.setup();
    setupFetchMock(
      fetchMock,
      folderFetchHandlers(() =>
        jsonResponse({ detail: { code: 'weight_file_not_found', message: 'No folder' } }, 404),
      ),
    );

    renderSetupPage();
    const inspector = await openQwenInspector(user);
    await user.click(within(inspector).getByRole('button', { name: 'Scarica cartella' }));

    expect(await within(inspector).findByRole('alert')).toHaveTextContent(/config\.json/);
  });

  it('allows downloading a GGUF repo with fitStatus unknown and null shape fields without calling /api/lab/fit (P1.26 F1)', async () => {
    const user = userEvent.setup();
    let fitCalls = 0;
    let downloadBody: unknown = null;

    setupFetchMock(fetchMock, [
      ['/api/auth/csrf', () => jsonResponse({ csrfToken: 'gguf-csrf-token' })],
      ['/api/lab/catalog/families', () => jsonResponse(FAMILIES_FIXTURE)],
      [
        (url) => url.startsWith('/api/lab/first-start/models'),
        () => jsonResponse(RUNNABLE_LLM_FIXTURE),
      ],
      [
        (url) => url.startsWith('/api/lab/catalog/models'),
        () =>
          jsonResponse({
            items: [
              {
                id: 'Qwen/Qwen2.5-0.5B-Instruct-GGUF',
                family: 'llm',
                downloads: 50000,
                likes: 200,
                gated: false,
                license: 'apache-2.0',
                lastModified: '2026-10-01T10:00:00Z',
              },
            ],
            total: 1,
          }),
      ],
      [
        (url) => url.startsWith('/api/lab/catalog/requirements'),
        () =>
          jsonResponse({
            modelId: 'Qwen/Qwen2.5-0.5B-Instruct-GGUF',
            numHiddenLayers: null,
            numKeyValueHeads: null,
            headDim: null,
            maxPositionEmbeddings: null,
            gated: false,
            license: 'apache-2.0',
            weightFiles: [
              {
                name: 'qwen2.5-0.5b-instruct-q4_k_m.gguf',
                sizeBytes: 400000000,
                format: 'gguf',
              },
            ],
            totalParameters: null,
            activeParameters: null,
            isMoe: false,
            numExperts: null,
            expertsPerToken: null,
            fitStatus: 'unknown',
          }),
      ],
      [
        (url) => url.startsWith('/api/lab/fit'),
        () => {
          fitCalls += 1;
          return jsonResponse({ detail: { code: 'invalid_model_config', message: 'No config' } }, 422);
        },
      ],
      [
        (url, init) => url === '/api/lab/models/downloads' && init?.method === 'POST',
        (_url, init) => {
          downloadBody = typeof init?.body === 'string' ? JSON.parse(init.body) : null;
          return jsonResponse(DOWNLOAD_JOB_READ, 202);
        },
      ],
    ]);

    renderSetupPage();
    expect(await screen.findByText('Qwen/Qwen3-0.6B')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Catalogo completo' }));
    const ggufCard = (await screen.findByText('Qwen/Qwen2.5-0.5B-Instruct-GGUF')).closest('article');
    await user.click(within(ggufCard!).getByRole('button', { name: /Dettagli e download/i }));

    const inspector = await screen.findByRole('region', { name: /Requisiti e download/i });
    expect(
      await within(inspector).findByText(
        'Stima non disponibile: il repository non ha config.json, quindi non sappiamo se il modello entra in memoria. Puoi comunque scaricarlo.',
      ),
    ).toBeInTheDocument();

    expect(fitCalls).toBe(0);
    expect(within(inspector).getByText('qwen2.5-0.5b-instruct-q4_k_m.gguf')).toBeInTheDocument();
    expect(within(inspector).queryByText(/null/i)).toBeNull();
    expect(within(inspector).getAllByText('—').length).toBeGreaterThanOrEqual(2);

    const downloadBtn = within(inspector).getByRole('button', { name: 'Scarica modello' });
    expect(downloadBtn).toBeEnabled();
    await user.click(downloadBtn);

    await waitFor(() => {
      expect(downloadBody).toEqual({
        modelId: 'Qwen/Qwen2.5-0.5B-Instruct-GGUF',
        fileName: 'qwen2.5-0.5b-instruct-q4_k_m.gguf',
      });
    });
  });

  it('keeps 422 invalid_model_config error state for non-GGUF repos without config (P1.26 F1)', async () => {
    const user = userEvent.setup();

    setupFetchMock(fetchMock, [
      ['/api/lab/catalog/families', () => jsonResponse(FAMILIES_FIXTURE)],
      [
        (url) => url.startsWith('/api/lab/first-start/models'),
        () => jsonResponse(RUNNABLE_LLM_FIXTURE),
      ],
      [
        (url) => url.startsWith('/api/lab/catalog/requirements'),
        () =>
          jsonResponse(
            { detail: { code: 'invalid_model_config', message: 'Missing config.json' } },
            422,
          ),
      ],
    ]);

    renderSetupPage();
    const inspector = await openQwenInspector(user);

    expect(await within(inspector).findByRole('alert')).toHaveTextContent(/config\.json/i);
    expect(within(inspector).queryByRole('button', { name: 'Scarica modello' })).toBeNull();
  });
});
