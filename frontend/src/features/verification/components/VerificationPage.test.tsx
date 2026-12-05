import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { clearCsrfToken } from '@/lib/http';
import { I18nProvider, LanguageSwitch } from '@/lib/i18n';
import { VerificationPage } from './VerificationPage';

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

const MACHINES_FIXTURE = {
  items: [
    {
      id: '00000000-0000-0000-0000-000000000001',
      name: 'Local Workstation',
      isLocal: true,
      status: 'online' as const,
      hardware: {
        os: 'Linux',
        osVersion: '6.8',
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
      name: 'llama.cpp',
      version: 'b4123',
      installed: true,
      memoryOverheadBytes: 0,
      weightFormats: ['gguf'],
      kvCacheTypes: ['f16'],
      minGpuArch: {},
      maxTokenProbabilities: 0,
      supportsToolCalls: false,
      cudaGraphs: false,
    },
    {
      name: 'openai-compatible',
      version: '1.0',
      installed: true,
      memoryOverheadBytes: 0,
      weightFormats: ['server-defined'],
      kvCacheTypes: [],
      minGpuArch: {},
      maxTokenProbabilities: 0,
      supportsToolCalls: false,
      cudaGraphs: false,
    },
    {
      name: 'managed',
      version: '1.0',
      installed: true,
      memoryOverheadBytes: 0,
      weightFormats: ['gguf'],
      kvCacheTypes: [],
      minGpuArch: {},
      maxTokenProbabilities: 0,
      supportsToolCalls: false,
      cudaGraphs: false,
    },
  ],
  total: 3,
};

const DOWNLOADS_FIXTURE = {
  items: [
    {
      id: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
      modelId: 'Qwen/Qwen2.5-0.5B-Instruct',
      fileName: 'qwen2.5-0.5b-Q4_K_M.gguf',
      kind: 'file' as const,
      sizeBytes: 450000000,
      sha256: 'a'.repeat(64),
      status: 'succeeded' as const,
    },
  ],
  total: 1,
};

const SANDBOX_SAFE_FIXTURE = {
  available: true,
  runtime: 'podman' as const,
  imagePresent: true,
  rootless: true,
  reason: null,
};

const VERIFY_JOB_FIXTURE = {
  id: '33333333-3333-4333-8333-333333333333',
  kind: 'verification',
  machineId: '00000000-0000-0000-0000-000000000001',
  status: 'queued' as const,
  progress: 0,
  message: null,
  createdAt: '2026-12-05T10:10:00Z',
};

const VERIFIED_GEN_JOB_FIXTURE = {
  id: '44444444-4444-4444-8444-444444444444',
  kind: 'verified_generation',
  machineId: '00000000-0000-0000-0000-000000000001',
  status: 'queued' as const,
  progress: 0,
  message: null,
  createdAt: '2026-12-05T10:15:00Z',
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
    if (url.startsWith('/api/lab/sandbox')) {
      return jsonResponse(SANDBOX_SAFE_FIXTURE);
    }
    if (url === '/api/lab/machines') {
      return jsonResponse(MACHINES_FIXTURE);
    }
    if (url.startsWith('/api/lab/engines')) {
      return jsonResponse(ENGINES_FIXTURE);
    }
    if (url.startsWith('/api/lab/models/downloads')) {
      return jsonResponse(DOWNLOADS_FIXTURE);
    }
    return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
  });
}

function renderVerificationPage(initialEntry = '/verification') {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <I18nProvider>
        <LanguageSwitch />
        <Routes>
          <Route path="/verification" element={<VerificationPage />} />
          <Route path="/machines" element={<div>Machines Page</div>} />
          <Route path="/setup" element={<div>Setup Page</div>} />
          <Route path="/login" element={<h1>Accedi</h1>} />
        </Routes>
      </I18nProvider>
    </MemoryRouter>,
  );
}

describe('VerificationPage (P7.4)', () => {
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

  it('shows sandbox loading state, error banner with retry on {detail:{code,message}}, and redirects on 401', async () => {
    const user = userEvent.setup();

    let resolvePending!: (res: Response) => void;
    setupFetchMock(fetchMock, {
      '/api/lab/sandbox?machineId=00000000-0000-0000-0000-000000000001': [
        () =>
          new Promise<Response>((resolve) => {
            resolvePending = resolve;
          }),
        () => jsonResponse(SANDBOX_SAFE_FIXTURE),
      ],
      '/api/lab/sandbox': [
        () =>
          new Promise<Response>((resolve) => {
            resolvePending = resolve;
          }),
        () => jsonResponse(SANDBOX_SAFE_FIXTURE),
      ],
    });

    const first = renderVerificationPage();
    expect(await screen.findByText(/Controllo stato sandbox/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(resolvePending).toBeTypeOf('function');
    });

    await act(async () => {
      resolvePending(
        jsonResponse({ detail: { code: 'machine_not_found', message: 'Machine missing' } }, 404),
      );
    });

    expect(await screen.findByText('machine_not_found')).toBeInTheDocument();
    expect(screen.getByText('Machine missing')).toBeInTheDocument();

    // Dangerous gates must be disabled while sandbox check errored
    expect(screen.getByRole('checkbox', { name: /Linter/i })).toBeDisabled();
    expect(screen.getByRole('checkbox', { name: /Esecuzione/i })).toBeDisabled();
    expect(screen.getByRole('checkbox', { name: /Sintassi/i })).not.toBeDisabled();

    // Retry recovers sandbox status
    await user.click(screen.getByRole('button', { name: 'Riprova' }));
    await waitFor(() => {
      expect(screen.getByRole('checkbox', { name: /Linter/i })).not.toBeDisabled();
    });
    first.unmount();

    // 401 redirects to /login
    setupFetchMock(fetchMock, {
      '/api/lab/machines': () =>
        jsonResponse({ detail: { code: 'not_authenticated', message: 'Login required' } }, 401),
    });
    renderVerificationPage();
    expect(await screen.findByRole('heading', { name: 'Accedi' })).toBeInTheDocument();
  });

  it('shows warning banner and disables dangerous gates when Docker is missing or runtime is not rootless', async () => {
    // Case 1: Docker missing / sandbox unavailable
    setupFetchMock(fetchMock, {
      '/api/lab/sandbox?machineId=00000000-0000-0000-0000-000000000001': () =>
        jsonResponse({
          available: false,
          runtime: null,
          imagePresent: false,
          rootless: false,
          reason: 'Docker binary not found on PATH',
        }),
    });

    const missingView = renderVerificationPage();
    const banner1 = await screen.findByRole('alert');
    expect(banner1).toHaveTextContent(/Docker binary not found on PATH/i);
    expect(screen.getByRole('checkbox', { name: /Linter/i })).toBeDisabled();
    expect(screen.getByRole('checkbox', { name: /Esecuzione/i })).toBeDisabled();
    expect(screen.getByRole('checkbox', { name: /Sintassi/i })).not.toBeDisabled();
    missingView.unmount();

    // Case 2: Runtime present (Docker) but rootless === false
    setupFetchMock(fetchMock, {
      '/api/lab/sandbox?machineId=00000000-0000-0000-0000-000000000001': () =>
        jsonResponse({
          available: true,
          runtime: 'docker',
          imagePresent: true,
          rootless: false,
          reason: null,
        }),
    });

    renderVerificationPage();
    const banner2 = await screen.findByRole('alert');
    expect(banner2).toHaveTextContent(/rootless/i);
    expect(screen.getByRole('checkbox', { name: /Linter/i })).toBeDisabled();
    expect(screen.getByRole('checkbox', { name: /Esecuzione/i })).toBeDisabled();
    expect(screen.getByRole('checkbox', { name: /Sintassi/i })).not.toBeDisabled();
  });

  it('validates snippet form, handles {detail:{code,message}} errors, disables sandbox gates on JSON, and streams per-gate results', async () => {
    const user = userEvent.setup();
    setupFetchMock(fetchMock, {
      '/api/lab/verifications': [
        () =>
          jsonResponse(
            { detail: { code: 'sandbox_busy', message: 'Four sandbox jobs already active' } },
            409,
          ),
        () => jsonResponse(VERIFY_JOB_FIXTURE, 202),
      ],
    });

    renderVerificationPage();
    await waitFor(() => {
      expect(screen.getByRole('checkbox', { name: /Linter/i })).not.toBeDisabled();
    });

    // Empty state before any job
    expect(screen.getByText(/Nessuna verifica avviata/i)).toBeInTheDocument();

    // Validation: submitting empty code fails locally without hitting POST /api/lab/verifications
    await user.click(screen.getByRole('button', { name: /Avvia verifica/i }));
    expect(await screen.findByText(/Inserisci il codice da verificare/i)).toBeInTheDocument();
    expect(
      fetchMock.mock.calls.filter(([url]) => url === '/api/lab/verifications'),
    ).toHaveLength(0);

    // Switching to JSON disables lint & execute
    await user.selectOptions(screen.getByLabelText(/Linguaggio/i), 'json');
    expect(screen.getByRole('checkbox', { name: /Linter/i })).toBeDisabled();
    expect(screen.getByRole('checkbox', { name: /Esecuzione/i })).toBeDisabled();

    // Switch back to Python and check all gates
    await user.selectOptions(screen.getByLabelText(/Linguaggio/i), 'python');
    await user.click(screen.getByRole('checkbox', { name: /Linter/i }));
    await user.click(screen.getByRole('checkbox', { name: /Esecuzione/i }));

    await user.type(screen.getByLabelText(/Codice/i), 'import os\nprint(1)');

    // 409 domain error
    await user.click(screen.getByRole('button', { name: /Avvia verifica/i }));
    expect(await screen.findByText('sandbox_busy')).toBeInTheDocument();
    expect(screen.getByText('Four sandbox jobs already active')).toBeInTheDocument();

    // 202 success + SSE per-gate results
    await user.click(screen.getByRole('button', { name: /Avvia verifica/i }));
    await waitFor(() => {
      expect(MockEventSource.instances.length).toBe(1);
    });

    const postCalls = fetchMock.mock.calls.filter(([url]) => url === '/api/lab/verifications');
    expect(postCalls).toHaveLength(2);
    const body = JSON.parse(postCalls[1]![1]!.body as string) as Record<string, unknown>;
    expect(body).toMatchObject({
      language: 'python',
      code: 'import os\nprint(1)',
      gates: ['syntax', 'lint', 'execute'],
      timeoutSeconds: 60,
    });

    const source = MockEventSource.instances[0]!;
    await act(async () => {
      source.emit('status', JSON.stringify({ status: 'running', progress: 50, message: 'Running gates' }));
      source.emit(
        'log',
        JSON.stringify({ seq: 0, line: JSON.stringify({ gate: 'syntax', passed: true, message: 'AST OK' }) }),
      );
      source.emit(
        'log',
        JSON.stringify({ seq: 1, line: JSON.stringify({ gate: 'lint', passed: false, message: 'F401 os unused' }) }),
      );
      source.emit(
        'log',
        JSON.stringify({ seq: 2, line: JSON.stringify({ done: { passed: false, failedGate: 'lint' } }) }),
      );
      source.emit('done', JSON.stringify({ status: 'succeeded', progress: 100, message: null }));
    });

    expect(await screen.findByText('AST OK')).toBeInTheDocument();
    expect(screen.getByText('F401 os unused')).toBeInTheDocument();
    expect(screen.getByText(/Verifica fallita al gate/i)).toBeInTheDocument();
  });

  it('supports verified generation: empty engines state, validation, server/managed engine rules, error, and attempt/temperature stream', async () => {
    const user = userEvent.setup();

    // Empty engines state links to /machines
    setupFetchMock(fetchMock, {
      '/api/lab/engines?machineId=00000000-0000-0000-0000-000000000001': () =>
        jsonResponse({ items: [], total: 0 }),
      '/api/lab/engines': () => jsonResponse({ items: [], total: 0 }),
    });

    const emptyView = renderVerificationPage('/verification?vtab=generate');
    expect(await screen.findByText(/Nessun motore configurato/i)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Vai a Macchine/i })).toHaveAttribute('href', '/machines');
    emptyView.unmount();

    // Populated state
    setupFetchMock(fetchMock, {
      '/api/lab/verified-generations': [
        () =>
          jsonResponse(
            { detail: { code: 'generation_running', message: 'Two live generations' } },
            409,
          ),
        () => jsonResponse(VERIFIED_GEN_JOB_FIXTURE, 202),
      ],
    });

    renderVerificationPage('/verification?vtab=generate');
    await waitFor(() => {
      expect(screen.getByLabelText(/Motore/i)).toBeInTheDocument();
    });

    // Server engine requires modelName, hides modelFile
    await user.selectOptions(screen.getByLabelText(/Motore/i), 'openai-compatible');
    expect(screen.getByLabelText(/Nome modello servito/i)).toBeInTheDocument();
    expect(screen.queryByLabelText(/File modello/i)).not.toBeInTheDocument();

    // Managed engine hides both modelFile and modelName
    await user.selectOptions(screen.getByLabelText(/Motore/i), 'managed');
    expect(screen.queryByLabelText(/Nome modello servito/i)).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/File modello/i)).not.toBeInTheDocument();

    // Switch back to llama.cpp and test validation
    await user.selectOptions(screen.getByLabelText(/Motore/i), 'llama.cpp');
    await user.click(screen.getByRole('button', { name: /Genera e verifica/i }));
    expect(await screen.findByText(/Inserisci un prompt/i)).toBeInTheDocument();

    // Fill prompt and hit 409 error first
    await user.type(screen.getByLabelText(/^Prompt$/i), 'Write add(a, b) in Python');
    await user.click(screen.getByRole('button', { name: /Genera e verifica/i }));
    expect(await screen.findByText('generation_running')).toBeInTheDocument();
    expect(screen.getByText('Two live generations')).toBeInTheDocument();

    // Retry -> 202 + stream attempts with temperature and gate results
    await user.click(screen.getByRole('button', { name: /Genera e verifica/i }));
    await waitFor(() => {
      expect(MockEventSource.instances.length).toBe(1);
    });

    const source = MockEventSource.instances[0]!;
    await act(async () => {
      source.emit('status', JSON.stringify({ status: 'running', progress: 40, message: 'Attempt 1' }));
      source.emit(
        'log',
        JSON.stringify({
          seq: 0,
          line: JSON.stringify({
            attempt: 1,
            temperature: 0.2,
            gates: [{ gate: 'syntax', passed: false, message: 'SyntaxError: invalid syntax' }],
          }),
        }),
      );
      source.emit(
        'log',
        JSON.stringify({
          seq: 1,
          line: JSON.stringify({
            attempt: 2,
            temperature: 0.4,
            gates: [
              { gate: 'syntax', passed: true, message: 'OK' },
              { gate: 'lint', passed: true, message: 'Clean' },
            ],
          }),
        }),
      );
      source.emit(
        'log',
        JSON.stringify({
          seq: 2,
          line: JSON.stringify({
            done: {
              passed: true,
              attempts: 2,
              code: 'def add(a, b):\n    return a + b',
              codeTruncated: true,
            },
          }),
        }),
      );
      source.emit('done', JSON.stringify({ status: 'succeeded', progress: 100, message: null }));
    });

    const attemptRegion = screen.getByTestId('verified-generation-attempts');
    expect(await within(attemptRegion).findByText('Tentativo 1')).toBeInTheDocument();
    expect(within(attemptRegion).getByText('Tentativo 2')).toBeInTheDocument();
    expect(within(attemptRegion).getByText(/0\.20/)).toBeInTheDocument();
    expect(within(attemptRegion).getByText(/0\.40/)).toBeInTheDocument();
    expect(within(attemptRegion).getByText('SyntaxError: invalid syntax')).toBeInTheDocument();
    expect(screen.getByText(/def add\(a, b\):/)).toBeInTheDocument();
    expect(screen.getByText(/troncato/i)).toBeInTheDocument();

    // Language switch to EN updates UI copy
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(screen.getByRole('heading', { name: 'Verification & Verified Generation' })).toBeInTheDocument();
    expect(within(attemptRegion).getByText('Attempt 1')).toBeInTheDocument();
    expect(within(attemptRegion).getAllByText('Passed').length).toBeGreaterThan(0);
  });

  it('maps 422 validation errors to fields and cancels a running verification job with CSRF', async () => {
    const user = userEvent.setup();
    setupFetchMock(fetchMock, {
      '/api/lab/verifications': [
        () =>
          jsonResponse(
            { detail: [{ loc: ['body', 'code'], msg: 'Code rejected by server' }] },
            422,
          ),
        () => jsonResponse(VERIFY_JOB_FIXTURE, 202),
      ],
      [`/api/lab/jobs/${VERIFY_JOB_FIXTURE.id}/cancel`]: () =>
        jsonResponse({ ...VERIFY_JOB_FIXTURE, status: 'cancelled' }, 200),
    });

    renderVerificationPage();
    await waitFor(() => {
      expect(screen.getByRole('checkbox', { name: /Linter/i })).not.toBeDisabled();
    });

    await user.type(screen.getByLabelText(/Codice/i), 'print(1)');
    await user.click(screen.getByRole('button', { name: /Avvia verifica/i }));
    expect(await screen.findByText('Code rejected by server')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Avvia verifica/i }));
    await waitFor(() => {
      expect(MockEventSource.instances.length).toBe(1);
    });

    const cancelBtn = await screen.findByRole('button', { name: /Annulla job/i });
    await user.click(cancelBtn);

    await waitFor(() => {
      expect(
        fetchMock.mock.calls.filter(
          ([url]) => url === `/api/lab/jobs/${VERIFY_JOB_FIXTURE.id}/cancel`,
        ),
      ).toHaveLength(1);
    });
  });
});
