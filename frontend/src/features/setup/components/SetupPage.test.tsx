import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { clearCsrfToken } from '@/lib/http';
import { I18nProvider, LanguageSwitch } from '@/lib/i18n';
import { SetupPage } from './SetupPage';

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
        reason: 'Fits via GPU + system RAM offload',
      },
    },
    {
      id: 'org/too-big-model',
      family: 'llm',
      downloads: 1200,
      likes: 10,
      gated: false,
      license: 'mit',
      lastModified: '2026-10-05T10:00:00Z',
      weightFile: 'big-Q4_K_M.gguf',
      fit: {
        verdict: 'too_big',
        estimated: true,
        weightBytes: 90000000000,
        kvCacheBytes: 268435456,
        overheadBytes: 1073741824,
        requiredBytes: 91342177280,
        gpuLayers: 0,
        totalLayers: 80,
        tokensPerSecond: null,
        diskOk: false,
        context: 4096,
        kvBits: 16,
        reason: null,
      },
    },
    {
      id: 'org/unknown-fit-model',
      family: 'llm',
      downloads: 500,
      likes: 5,
      gated: false,
      license: 'mit',
      lastModified: '2026-10-01T10:00:00Z',
      weightFile: 'unk.gguf',
      fit: {
        verdict: 'unknown',
        estimated: true,
        weightBytes: null,
        kvCacheBytes: null,
        overheadBytes: 1073741824,
        requiredBytes: null,
        gpuLayers: 0,
        totalLayers: 1,
        tokensPerSecond: null,
        diskOk: null,
        context: 4096,
        kvBits: 16,
        reason: 'Missing config.json',
      },
    },
  ],
  total: 4,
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
    <I18nProvider>
      <LanguageSwitch />
      <MemoryRouter initialEntries={['/setup']}>
        <Routes>
          <Route path="/setup" element={<SetupPage />} />
          <Route path="/setup/:org/:name" element={<div>Model detail route</div>} />
          <Route path="/login" element={<div>Login page</div>} />
        </Routes>
      </MemoryRouter>
    </I18nProvider>,
  );
}

describe('SetupPage (P1c pass 2)', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    localStorage.clear();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('shows estimated fit verdicts without % match in Italian and English, and switches family to MDL', async () => {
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

    expect(screen.getByRole('heading', { name: 'Modelli' })).toBeInTheDocument();
    expect(await screen.findByText('Qwen/Qwen3-0.6B')).toBeInTheDocument();

    expect(document.body.textContent).not.toMatch(/%\s*match/i);
    expect(screen.getByText(/Tutto su GPU.*stimato/i)).toBeInTheDocument();
    expect(screen.getByText(/18 di 28 layer su GPU.*stimato/i)).toBeInTheDocument();
    expect(screen.getByText(/Troppo grande.*stimato/i)).toBeInTheDocument();
    expect(screen.getByText(/Sconosciuto.*stimato/i)).toBeInTheDocument();
    expect(screen.getByText('Fits via GPU + system RAM offload')).toBeInTheDocument();

    // Thin bars: hidden for unknown (3 bars rendered for 4 cards)
    expect(screen.getAllByTestId('fit-verdict-bar')).toHaveLength(3);

    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(screen.getByRole('heading', { name: 'Models' })).toBeInTheDocument();
    expect(screen.getByText(/All on GPU.*estimated/i)).toBeInTheDocument();
    expect(screen.getByText(/18 of 28 layers on GPU.*estimated/i)).toBeInTheDocument();
    expect(screen.getByText(/Too big.*estimated/i)).toBeInTheDocument();
    expect(screen.getByText(/Unknown.*estimated/i)).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/%\s*match/i);

    await user.click(screen.getByRole('button', { name: 'MDL' }));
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
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(await screen.findByText('Qwen/Qwen3-0.6B')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Full catalog' }));
    expect(await screen.findByText('mistralai/Mistral-7B-Instruct-v0.3')).toBeInTheDocument();

    const searchInput = screen.getByLabelText('Search models');
    await user.type(searchInput, 'Mistral');

    const gatedSelect = screen.getByLabelText('Access filter');
    await user.selectOptions(gatedSelect, 'true');

    await user.click(screen.getByRole('button', { name: 'Search' }));

    await waitFor(() => {
      const lastUrl = seenUrls[seenUrls.length - 1] ?? '';
      expect(lastUrl).toContain('family=llm');
      expect(lastUrl).toContain('q=Mistral');
      expect(lastUrl).toContain('gated=true');
    });
  });

  it('navigates to /setup/:org/:name when clicking a model card', async () => {
    const user = userEvent.setup();

    setupFetchMock(fetchMock, [
      ['/api/lab/catalog/families', () => jsonResponse(FAMILIES_FIXTURE)],
      [
        (url) => url.startsWith('/api/lab/first-start/models'),
        () => jsonResponse(RUNNABLE_LLM_FIXTURE),
      ],
    ]);

    renderSetupPage();

    const qwenLink = await screen.findByRole('link', { name: 'Qwen/Qwen3-0.6B' });
    expect(qwenLink).toHaveAttribute('href', '/setup/Qwen/Qwen3-0.6B');
    await user.click(qwenLink);
    expect(await screen.findByText('Model detail route')).toBeInTheDocument();
  });

  it('renders empty state, 403 error, and redirects to /login on 401', async () => {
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

    setupFetchMock(fetchMock, [
      [
        '/api/lab/catalog/families',
        () => jsonResponse({ detail: { code: 'forbidden', message: 'Forbidden' } }, 403),
      ],
    ]);

    const secondRender = renderSetupPage();
    expect(await screen.findByRole('alert')).toHaveTextContent(/Non hai i permessi/i);
    secondRender.unmount();

    setupFetchMock(fetchMock, [
      [
        '/api/lab/catalog/families',
        () => jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in' } }, 401),
      ],
    ]);

    renderSetupPage();
    expect(await screen.findByText('Login page')).toBeInTheDocument();
  });
});
