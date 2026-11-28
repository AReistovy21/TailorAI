import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { clearCsrfToken } from '@/lib/http';
import { I18nProvider, LanguageSwitch } from '@/lib/i18n';
import { ModelDetailPage } from './ModelDetailPage';

type Listener = (event: Event) => void;

class MockEventSource {
  static instances: MockEventSource[] = [];
  readonly url: string;
  readonly close = vi.fn(() => {
    this.closed = true;
  });
  closed = false;
  private listeners = new Map<string, Set<Listener>>();

  constructor(url: string) {
    this.url = url;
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
    if (!set) return;
    for (const listener of set) {
      listener(event);
    }
  }
}

const REQUIREMENTS_OPEN = {
  modelId: 'unsloth/Inkling-2-Mini-GGUF',
  numHiddenLayers: 48,
  numKeyValueHeads: 8,
  headDim: 128,
  maxPositionEmbeddings: 32768,
  gated: false,
  license: 'apache-2.0',
  weightFiles: [
    { name: 'Inkling-2-Mini-UD-IQ1_S.gguf', sizeBytes: 7760000000, format: 'gguf' },
    { name: 'Inkling-2-Mini-UD-IQ4_XS.gguf', sizeBytes: 15730000000, format: 'gguf' },
  ],
  totalParameters: 26000000000,
  activeParameters: 26000000000,
  isMoe: false,
  numExperts: null,
  expertsPerToken: null,
  fitStatus: 'available' as const,
};

const FIT_FIXTURE = {
  verdict: 'hybrid' as const,
  estimated: true as const,
  weightBytes: 7760000000,
  kvCacheBytes: 268435456,
  overheadBytes: 1073741824,
  requiredBytes: 9101877248,
  gpuLayers: 32,
  totalLayers: 48,
  tokensPerSecond: 38.0,
  diskOk: true,
  context: 4096,
  kvBits: 16,
  reason: null,
};

const DOWNLOAD_JOB_ID = '550e8400-e29b-41d4-a716-446655440000';
const GEN_JOB_ID = '660e8400-e29b-41d4-a716-446655440000';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function renderModelDetail(path = '/setup/unsloth/Inkling-2-Mini-GGUF') {
  return render(
    <I18nProvider>
      <LanguageSwitch />
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/setup/:org/:name" element={<ModelDetailPage />} />
          <Route path="/setup" element={<div>Setup browser</div>} />
          <Route path="/machines" element={<div>Machines page</div>} />
          <Route path="/settings" element={<div>Settings page</div>} />
          <Route path="/login" element={<div>Login page</div>} />
        </Routes>
      </MemoryRouter>
    </I18nProvider>,
  );
}

describe('ModelDetailPage (P1c pass 2)', () => {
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

  it('renders fit verdict without % match and P3 evaluation placeholder without making evaluation calls', async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url.startsWith('/api/lab/catalog/requirements')) return jsonResponse(REQUIREMENTS_OPEN);
      if (url.startsWith('/api/lab/fit')) return jsonResponse(FIT_FIXTURE);
      if (url.startsWith('/api/lab/machines')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/engines')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/engine-manager/installed')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/engine-manager/sessions')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/models/downloads')) return jsonResponse({ items: [], total: 0 });
      return jsonResponse({ detail: { code: 'not_found', message: `Unexpected ${url}` } }, 404);
    });

    renderModelDetail();

    expect(await screen.findByText(/I risultati di valutazione arrivano con la fase P3/i)).toBeInTheDocument();
    expect(await screen.findByText(/32 di 48 layer su GPU.*stimato/i)).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/%\s*match/i);

    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(await screen.findByText(/Evaluation results arrive with phase P3/i)).toBeInTheDocument();
    expect(screen.getByText(/32 of 48 layers on GPU.*estimated/i)).toBeInTheDocument();

    const calledUrls = fetchMock.mock.calls.map(([u]) => String(u));
    expect(calledUrls.some((u) => u.includes('eval') || u.includes('kld') || u.includes('benchmark'))).toBe(
      false,
    );
  });

  it('shows gated notice linking to /settings when starting download without a saved HF token, and allows download when isSet is true (P1c.8c)', async () => {
    const user = userEvent.setup();
    let isSet = false;

    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'csrf-gated' });
      if (url === '/api/auth/hf-token') return jsonResponse({ isSet });
      if (url.startsWith('/api/lab/catalog/requirements')) {
        return jsonResponse({ ...REQUIREMENTS_OPEN, gated: true });
      }
      if (url.startsWith('/api/lab/fit')) return jsonResponse(FIT_FIXTURE);
      if (url.startsWith('/api/lab/machines')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/engines')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/engine-manager/installed')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/engine-manager/sessions')) return jsonResponse({ items: [], total: 0 });
      if (url === '/api/lab/models/downloads' && init?.method === 'POST') {
        return jsonResponse(
          {
            id: DOWNLOAD_JOB_ID,
            kind: 'model_download',
            machineId: '00000000-0000-0000-0000-000000000001',
            status: 'queued',
            progress: 0,
            message: 'In coda',
            createdAt: '2026-11-22T12:00:00Z',
          },
          202,
        );
      }
      if (url.startsWith('/api/lab/models/downloads')) return jsonResponse({ items: [], total: 0 });
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    const first = renderModelDetail();
    await user.click(screen.getByRole('radio', { name: 'EN' }));

    expect(await screen.findByRole('button', { name: 'Download' })).toBeInTheDocument();
    expect(screen.queryByText(/Token entry is not available yet/i)).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Download' }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent(/Gated model/i);
    expect(screen.getByRole('link', { name: /Add HF token|Settings/i })).toHaveAttribute(
      'href',
      '/settings',
    );
    expect(
      fetchMock.mock.calls.some(([u, init]) => u === '/api/lab/models/downloads' && init?.method === 'POST'),
    ).toBe(false);
    first.unmount();

    isSet = true;
    renderModelDetail();
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    await user.click(await screen.findByRole('button', { name: 'Download' }));

    await waitFor(() => {
      expect(
        fetchMock.mock.calls.some(([u, init]) => u === '/api/lab/models/downloads' && init?.method === 'POST'),
      ).toBe(true);
    });
  });

  it('drives ready -> downloading -> done SHA-256 verified weight states via SSE', async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'csrf-1' });
      if (url.startsWith('/api/lab/catalog/requirements')) return jsonResponse(REQUIREMENTS_OPEN);
      if (url.startsWith('/api/lab/fit')) return jsonResponse(FIT_FIXTURE);
      if (url.startsWith('/api/lab/machines')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/engines')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/engine-manager/installed')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/engine-manager/sessions')) return jsonResponse({ items: [], total: 0 });
      if (url === '/api/lab/models/downloads' && init?.method === 'POST') {
        return jsonResponse(
          {
            id: DOWNLOAD_JOB_ID,
            kind: 'model_download',
            machineId: '00000000-0000-0000-0000-000000000001',
            status: 'queued',
            progress: 0,
            message: 'In coda',
            createdAt: '2026-11-22T12:00:00Z',
          },
          202,
        );
      }
      if (url === `/api/lab/models/downloads/${DOWNLOAD_JOB_ID}`) {
        return jsonResponse({
          id: DOWNLOAD_JOB_ID,
          modelId: 'unsloth/Inkling-2-Mini-GGUF',
          fileName: 'Inkling-2-Mini-UD-IQ1_S.gguf',
          kind: 'file',
          sizeBytes: 7760000000,
          sha256: 'b'.repeat(64),
          status: 'succeeded',
        });
      }
      if (url.startsWith('/api/lab/models/downloads')) return jsonResponse({ items: [], total: 0 });
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderModelDetail();
    await user.click(screen.getByRole('radio', { name: 'EN' }));

    expect(await screen.findByText(/Ready to download/i)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Download' }));

    await waitFor(() => {
      expect(MockEventSource.instances).toHaveLength(1);
    });

    const stream = MockEventSource.instances[0]!;
    act(() => {
      stream.emit(
        'status',
        JSON.stringify({
          status: 'running',
          progress: 44,
          message: 'Downloading',
          bytesPerSecond: 38000000,
          etaSeconds: 112,
        }),
      );
    });
    expect(await screen.findByText(/44%/)).toBeInTheDocument();
    expect(screen.getByText(/38\.0 MB\/s|38 MB\/s/)).toBeInTheDocument();
    expect(screen.getByText(/1 min 52 s left/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Cancel' })).toBeInTheDocument();

    act(() => {
      stream.emit(
        'status',
        JSON.stringify({
          status: 'running',
          progress: 50,
          message: 'Working',
          bytesPerSecond: null,
          etaSeconds: null,
        }),
      );
    });
    expect(await screen.findByText(/50%/)).toBeInTheDocument();
    expect(screen.queryByText(/MB\/s|KB\/s|B\/s|GB\/s/)).not.toBeInTheDocument();
    expect(screen.queryByText(/left|NaN/i)).not.toBeInTheDocument();

    act(() => {
      stream.emit('done', JSON.stringify({ status: 'succeeded', progress: 100, message: 'Verified' }));
    });

    expect(await screen.findByText(/SHA-256 verified/i)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Show in Machines' })).toHaveAttribute('href', '/machines');
  });

  it('streams "Try on this machine" via POST /api/lab/generate and stores measured result in component state only (never localStorage)', async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'csrf-try' });
      if (url.startsWith('/api/lab/catalog/requirements')) return jsonResponse(REQUIREMENTS_OPEN);
      if (url.startsWith('/api/lab/fit')) return jsonResponse(FIT_FIXTURE);
      if (url.startsWith('/api/lab/machines')) return jsonResponse({ items: [], total: 0 });
      if (url === '/api/lab/engines') {
        return jsonResponse({
          items: [
            {
              name: 'llama.cpp',
              version: 'b4123',
              installed: true,
              memoryOverheadBytes: 1073741824,
              weightFormats: ['gguf', 'Q4_K_M'],
              kvCacheTypes: ['f16'],
              minGpuArch: {},
              maxTokenProbabilities: 20,
              supportsToolCalls: false,
              cudaGraphs: true,
            },
          ],
          total: 1,
        });
      }
      if (url.startsWith('/api/lab/engine-manager/installed')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/engine-manager/sessions')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/models/downloads')) {
        return jsonResponse({
          items: [
            {
              id: DOWNLOAD_JOB_ID,
              modelId: 'unsloth/Inkling-2-Mini-GGUF',
              fileName: 'Inkling-2-Mini-UD-IQ1_S.gguf',
              kind: 'file',
              sizeBytes: 7760000000,
              sha256: 'b'.repeat(64),
              status: 'succeeded',
            },
          ],
          total: 1,
        });
      }
      if (url === '/api/lab/generate' && init?.method === 'POST') {
        return jsonResponse(
          {
            id: GEN_JOB_ID,
            kind: 'generate',
            machineId: '00000000-0000-0000-0000-000000000001',
            status: 'queued',
            progress: 0,
            message: 'Queued',
            createdAt: '2026-11-22T12:00:00Z',
          },
          202,
        );
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderModelDetail();
    await user.click(screen.getByRole('radio', { name: 'EN' }));

    const tryCard = await screen.findByRole('region', { name: /Try on this machine/i });
    const promptInput = within(tryCard).getByLabelText(/Prompt/i);
    await user.type(promptInput, 'Explain quantization in two sentences.');
    await user.click(within(tryCard).getByRole('button', { name: 'Run on this machine' }));

    await waitFor(() => {
      expect(MockEventSource.instances).toHaveLength(1);
    });
    const stream = MockEventSource.instances[0]!;

    act(() => {
      stream.emit('log', JSON.stringify({ seq: 0, line: JSON.stringify({ text: 'Quantization shrinks weights.' }) }));
      stream.emit(
        'log',
        JSON.stringify({
          seq: 1,
          line: JSON.stringify({ done: { tokens: 12, tokensPerSecond: 41.2, calibrated: true } }),
        }),
      );
      stream.emit('done', JSON.stringify({ status: 'succeeded', progress: 100, message: 'Done' }));
    });

    expect(await within(tryCard).findByText('Quantization shrinks weights.')).toBeInTheDocument();
    expect(within(tryCard).getByText(/Measured 41\.2 tok\/s/i)).toBeInTheDocument();
    expect(within(tryCard).getByText(/^Estimated 38\.0 tok\/s$/i)).toBeInTheDocument();
    expect(within(tryCard).getByText(/Saved on this card/i)).toBeInTheDocument();
    // Only language choice may exist in localStorage; never generation output.
    expect(localStorage.getItem('tailorai.language')).toBe('en');
    expect(localStorage.length).toBe(1);
  });

  it('skips /api/lab/fit when fitStatus is unknown and allows downloading GGUF weight file', async () => {
    const user = userEvent.setup();
    let fitCalls = 0;

    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'csrf-gguf' });
      if (url.startsWith('/api/lab/catalog/requirements')) {
        return jsonResponse({
          ...REQUIREMENTS_OPEN,
          numHiddenLayers: null,
          numKeyValueHeads: null,
          headDim: null,
          maxPositionEmbeddings: null,
          totalParameters: null,
          fitStatus: 'unknown',
        });
      }
      if (url.startsWith('/api/lab/fit')) {
        fitCalls += 1;
        return jsonResponse({ detail: { code: 'invalid_model_config', message: 'No config' } }, 422);
      }
      if (url.startsWith('/api/lab/machines')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/engines')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/engine-manager/installed')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/engine-manager/sessions')) return jsonResponse({ items: [], total: 0 });
      if (url === '/api/lab/models/downloads' && init?.method === 'POST') {
        return jsonResponse(
          {
            id: DOWNLOAD_JOB_ID,
            kind: 'model_download',
            machineId: '00000000-0000-0000-0000-000000000001',
            status: 'queued',
            progress: 0,
            message: 'In coda',
            createdAt: '2026-11-22T12:00:00Z',
          },
          202,
        );
      }
      if (url.startsWith('/api/lab/models/downloads')) return jsonResponse({ items: [], total: 0 });
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderModelDetail();

    expect(await screen.findByText(/config\.json/i)).toBeInTheDocument();
    expect(fitCalls).toBe(0);
    await user.click(screen.getByRole('button', { name: 'Scarica' }));
    await waitFor(() => {
      expect(MockEventSource.instances).toHaveLength(1);
    });
  });

  it('recalculates fit when clicking a quantization row and handles 422/409 download errors', async () => {
    const user = userEvent.setup();
    const fitUrls: string[] = [];
    let attempt = 0;

    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'csrf-2' });
      if (url.startsWith('/api/lab/catalog/requirements')) return jsonResponse(REQUIREMENTS_OPEN);
      if (url.startsWith('/api/lab/fit')) {
        fitUrls.push(url);
        return jsonResponse(FIT_FIXTURE);
      }
      if (url.startsWith('/api/lab/machines')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/engines')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/engine-manager/installed')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/engine-manager/sessions')) return jsonResponse({ items: [], total: 0 });
      if (url === '/api/lab/models/downloads' && init?.method === 'POST') {
        attempt += 1;
        if (attempt === 1) {
          return jsonResponse({ detail: { code: 'hash_unavailable', message: 'No SHA-256' } }, 422);
        }
        return jsonResponse({ detail: { code: 'download_already_running', message: 'Running' } }, 409);
      }
      if (url.startsWith('/api/lab/models/downloads')) return jsonResponse({ items: [], total: 0 });
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderModelDetail();

    const secondQuantBtn = await screen.findByRole('button', { name: /Inkling-2-Mini-UD-IQ4_XS\.gguf/i });
    await user.click(secondQuantBtn);

    await waitFor(() => {
      expect(fitUrls.some((u) => u.includes('weightFile=Inkling-2-Mini-UD-IQ4_XS.gguf'))).toBe(true);
    });

    await user.click(screen.getByRole('button', { name: 'Scarica' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/SHA-256/i);

    await user.click(screen.getByRole('button', { name: 'Scarica' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/download.*già in corso/i);
  });
});
