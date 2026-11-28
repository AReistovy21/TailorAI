import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { clearCsrfToken } from '@/lib/http';
import { I18nProvider, LanguageSwitch } from '@/lib/i18n';
import { InferenceProfilesPage } from './InferenceProfilesPage';

const ENGINES_FIXTURE = {
  items: [
    {
      name: 'llama.cpp',
      version: 'b4123',
      installed: true,
      memoryOverheadBytes: 512000000,
      weightFormats: ['F16', 'Q4_K_M', 'Q8_0'],
      kvCacheTypes: ['f16', 'q8_0', 'q4_0'],
      minGpuArch: {},
      maxTokenProbabilities: 128,
      supportsToolCalls: true,
      cudaGraphs: true,
    },
    {
      name: 'custom-engine',
      version: '1.2.0',
      installed: true,
      memoryOverheadBytes: 512000000,
      weightFormats: ['F16'],
      kvCacheTypes: ['f16'],
      minGpuArch: {},
      maxTokenProbabilities: 0,
      supportsToolCalls: false,
      cudaGraphs: false,
    },
    {
      name: 'vllm',
      version: '0.6.3',
      installed: true,
      memoryOverheadBytes: 1024000000,
      weightFormats: ['AWQ', 'GPTQ'],
      kvCacheTypes: ['fp8', 'fp16'],
      minGpuArch: { AWQ: '8.0' },
      maxTokenProbabilities: 5,
      supportsToolCalls: true,
      cudaGraphs: true,
    },
    {
      name: 'transformers',
      version: '4.46.0',
      installed: true,
      memoryOverheadBytes: 1024000000,
      weightFormats: ['safetensors'],
      kvCacheTypes: [],
      minGpuArch: {},
      maxTokenProbabilities: 0,
      supportsToolCalls: false,
      cudaGraphs: false,
    },
  ],
  total: 4,
};

const PROFILE_FAST = {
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

const PROFILE_PRECISE = {
  id: '22222222-2222-4222-8222-222222222222',
  name: 'Codice preciso',
  engine: 'custom-engine',
  kvCacheType: 'f16',
  cudaGraphs: false,
  contextSize: 16384,
  temperature: 0.1,
  topP: 0.95,
  topK: 40,
  createdAt: '2026-11-27T12:00:00Z',
  updatedAt: '2026-11-27T12:00:00Z',
};

const PROFILE_BASE = {
  id: '33333333-3333-4333-8333-333333333333',
  name: 'Locale base',
  engine: 'transformers',
  kvCacheType: null,
  cudaGraphs: false,
  contextSize: 8192,
  temperature: null,
  topP: null,
  topK: null,
  createdAt: '2026-11-21T10:00:00Z',
  updatedAt: '2026-11-21T10:00:00Z',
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
    const method = (init?.method ?? 'GET').toUpperCase();
    const methodKey = `${method} ${url}`;
    const queue = queues.get(methodKey) ?? queues.get(url);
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
    if (url.startsWith('/api/lab/inference-profiles?')) {
      return jsonResponse({
        items: [PROFILE_FAST, PROFILE_PRECISE, PROFILE_BASE],
        total: 3,
      });
    }
    return jsonResponse({ detail: { code: 'not_found', message: `Unmocked ${method} ${url}` } }, 404);
  });
}

function renderInferenceProfilesPage(withSwitch = false) {
  return render(
    <I18nProvider>
      <MemoryRouter initialEntries={['/inference-profiles']}>
        <Routes>
          <Route
            path="/inference-profiles"
            element={
              <>
                {withSwitch ? <LanguageSwitch /> : null}
                <InferenceProfilesPage />
              </>
            }
          />
          <Route path="/login" element={<div>Login page</div>} />
        </Routes>
      </MemoryRouter>
    </I18nProvider>,
  );
}

describe('InferenceProfilesPage (P2.10d)', () => {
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

  it('renders loading, populated list with pagination, empty state, error state with retry, and 401 redirect', async () => {
    const user = userEvent.setup();
    let resolveInitialProfiles!: (res: Response) => void;
    const pendingProfiles = new Promise<Response>((resolve) => {
      resolveInitialProfiles = resolve;
    });

    setupFetchMock(fetchMock, {
      'GET /api/lab/inference-profiles?limit=20&offset=0': [
        () => pendingProfiles,
        () => jsonResponse({ items: [PROFILE_FAST, PROFILE_PRECISE], total: 22 }),
      ],
      'GET /api/lab/inference-profiles?limit=20&offset=20': () =>
        jsonResponse({ items: [PROFILE_BASE], total: 22 }),
    });

    const first = renderInferenceProfilesPage(true);

    // Loading state
    expect(
      await screen.findByText(/Caricamento dei profili di inferenza e delle capacità dei motori/i),
    ).toBeInTheDocument();

    // Populated page 1
    resolveInitialProfiles(jsonResponse({ items: [PROFILE_FAST, PROFILE_PRECISE], total: 22 }));
    expect(await screen.findByText('Ragionamento veloce')).toBeInTheDocument();
    expect(
      screen.getByText(/kv=q8_0 · cuda_graphs=on · ctx=32768 · temp=0.2 · top_p=0.9/),
    ).toBeInTheDocument();
    expect(screen.getByText('1–2 di 22')).toBeInTheDocument();

    // Pagination Next -> page 2
    await user.click(screen.getByRole('button', { name: 'Successivo' }));
    expect(await screen.findByText('Locale base')).toBeInTheDocument();
    expect(screen.getByText(/ctx=8192 · predefiniti motore/)).toBeInTheDocument();
    expect(screen.getByText('21–21 di 22')).toBeInTheDocument();

    // English labels
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(screen.getByRole('heading', { name: 'Inference profiles' })).toBeInTheDocument();
    expect(screen.getByText(/ctx=8192 · engine defaults/)).toBeInTheDocument();
    expect(screen.getByText('21–21 of 22')).toBeInTheDocument();
    first.unmount();

    // Empty state
    localStorage.clear();
    setupFetchMock(fetchMock, {
      'GET /api/lab/inference-profiles?limit=20&offset=0': () =>
        jsonResponse({ items: [], total: 0 }),
    });
    const emptyRender = renderInferenceProfilesPage();
    expect(await screen.findByText('Nessun profilo di inferenza salvato')).toBeInTheDocument();
    expect(screen.getByText('0 profili')).toBeInTheDocument();
    emptyRender.unmount();

    // Error state + Retry
    let attempts = 0;
    setupFetchMock(fetchMock, {
      'GET /api/lab/inference-profiles?limit=20&offset=0': () => {
        attempts += 1;
        if (attempts === 1) {
          return jsonResponse(
            { detail: { code: 'lab_database_unavailable', message: 'Lab DB offline' } },
            503,
          );
        }
        return jsonResponse({ items: [PROFILE_FAST], total: 1 });
      },
    });
    const errorRender = renderInferenceProfilesPage();
    const alert = await screen.findByRole('alert');
    expect(within(alert).getByText(/lab_database_unavailable/i)).toBeInTheDocument();
    await user.click(within(alert).getByRole('button', { name: 'Riprova' }));
    expect(await screen.findByText('Ragionamento veloce')).toBeInTheDocument();
    errorRender.unmount();

    // 401 redirect
    setupFetchMock(fetchMock, {
      'GET /api/lab/inference-profiles?limit=20&offset=0': () =>
        jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in' } }, 401),
    });
    renderInferenceProfilesPage();
    expect(await screen.findByText('Login page')).toBeInTheDocument();
  });

  it('validates ranges (temperature 2.5 blocks submit) and creates a profile on happy path', async () => {
    const user = userEvent.setup();
    const createdProfile = {
      id: '44444444-4444-4444-8444-444444444444',
      name: 'Nuovo profilo',
      engine: 'llama.cpp',
      kvCacheType: 'q8_0',
      cudaGraphs: true,
      contextSize: 32768,
      temperature: 0.7,
      topP: 0.9,
      topK: 40,
      createdAt: '2026-11-28T01:00:00Z',
      updatedAt: '2026-11-28T01:00:00Z',
    };

    let listCount = 0;
    setupFetchMock(fetchMock, {
      'GET /api/lab/inference-profiles?limit=20&offset=0': () => {
        listCount += 1;
        return jsonResponse(
          listCount === 1
            ? { items: [PROFILE_PRECISE], total: 1 }
            : { items: [createdProfile, PROFILE_PRECISE], total: 2 },
        );
      },
      'POST /api/lab/inference-profiles': () => jsonResponse(createdProfile, 201),
    });

    renderInferenceProfilesPage();

    await user.click(await screen.findByRole('button', { name: /\+ Nuovo profilo/i }));
    expect(await screen.findByRole('heading', { name: 'Nuovo profilo di inferenza' })).toBeInTheDocument();

    const nameInput = screen.getByLabelText(/Nome profilo/i);
    const kvSelect = screen.getByLabelText(/Tipo KV cache/i);
    const cudaSwitch = screen.getByRole('switch', { name: /CUDA graphs/i });
    const ctxInput = screen.getByLabelText(/Dimensione contesto/i);
    const tempInput = screen.getByLabelText(/Temperatura/i);
    const topPInput = screen.getByLabelText(/Top P/i);
    const topKInput = screen.getByLabelText(/Top K/i);

    await user.type(nameInput, 'Nuovo profilo');
    await user.selectOptions(kvSelect, 'q8_0');
    await user.click(cudaSwitch);
    await user.type(ctxInput, '32768');
    await user.type(tempInput, '2.5');
    await user.type(topPInput, '0.9');
    await user.type(topKInput, '40');

    // Temperature 2.5 blocks submit
    await user.click(screen.getByRole('button', { name: 'Salva profilo' }));
    expect(await screen.findByText(/Inserisci un valore compreso tra 0 e 2\./i)).toBeInTheDocument();
    expect(
      fetchMock.mock.calls.some(
        ([url, init]) => url === '/api/lab/inference-profiles' && init?.method === 'POST',
      ),
    ).toBe(false);

    // Fix temperature -> submit sends contract payload and new row appears
    await user.clear(tempInput);
    await user.type(tempInput, '0.7');
    await user.click(screen.getByRole('button', { name: 'Salva profilo' }));

    await waitFor(() => {
      const postCall = fetchMock.mock.calls.find(
        ([url, init]) => url === '/api/lab/inference-profiles' && init?.method === 'POST',
      );
      expect(postCall).toBeDefined();
      expect(JSON.parse(postCall![1]!.body as string)).toEqual({
        name: 'Nuovo profilo',
        engine: 'llama.cpp',
        kvCacheType: 'q8_0',
        cudaGraphs: true,
        contextSize: 32768,
        temperature: 0.7,
        topP: 0.9,
        topK: 40,
      });
    });

    expect(await screen.findByText('Nuovo profilo')).toBeInTheDocument();
  });

  it('shows Runtime options per engine capabilities and resets unsupported options when engine changes', async () => {
    const user = userEvent.setup();
    setupFetchMock(fetchMock, {
      'POST /api/lab/inference-profiles': () => jsonResponse(PROFILE_BASE, 201),
    });

    renderInferenceProfilesPage(true);
    await user.click(await screen.findByRole('button', { name: /\+ Nuovo profilo/i }));

    // llama.cpp: KV cache + CUDA graphs
    const engineSelect = screen.getByLabelText(/Motore/i);
    expect(engineSelect).toHaveValue('llama.cpp');
    expect(screen.getByText(/Tipi supportati da questo motore: f16, q8_0, q4_0/i)).toBeInTheDocument();
    expect(screen.getByRole('switch', { name: /CUDA graphs/i })).toBeInTheDocument();

    const kvSelect = screen.getByLabelText(/Tipo KV cache/i);
    expect(within(kvSelect).getAllByRole('option').map((o) => (o as HTMLOptionElement).value)).toEqual([
      '',
      'f16',
      'q8_0',
      'q4_0',
    ]);
    await user.selectOptions(kvSelect, 'q8_0');
    await user.click(screen.getByRole('switch', { name: /CUDA graphs/i }));
    expect(screen.getByRole('switch', { name: /CUDA graphs/i })).toHaveAttribute('aria-checked', 'true');

    // Switch to custom-engine (KV cache only, no CUDA graphs; q8_0 unsupported -> reset to default '')
    await user.selectOptions(engineSelect, 'custom-engine');
    expect(screen.queryByRole('switch', { name: /CUDA graphs/i })).not.toBeInTheDocument();
    expect(screen.getByText(/Tipi supportati da questo motore: f16/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Tipo KV cache/i)).toHaveValue('');

    // Select f16 on custom-engine, then switch to transformers (no options -> whole group hidden)
    await user.selectOptions(screen.getByLabelText(/Tipo KV cache/i), 'f16');
    await user.selectOptions(engineSelect, 'transformers');
    expect(screen.queryByText('Opzioni runtime')).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/Tipo KV cache/i)).not.toBeInTheDocument();
    expect(screen.queryByRole('switch', { name: /CUDA graphs/i })).not.toBeInTheDocument();
    expect(
      screen.getByText(/Nessun tipo di KV cache o supporto CUDA graphs dichiarato da transformers\./i),
    ).toBeInTheDocument();

    // Verify EN text when switched
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(
      screen.getByText(/No KV cache type or CUDA graphs support declared by transformers\./i),
    ).toBeInTheDocument();

    // Submit with transformers -> sends kvCacheType: null, cudaGraphs: false (reset!)
    await user.type(screen.getByLabelText(/Profile name/i), 'Base local');
    await user.click(screen.getByRole('button', { name: 'Save profile' }));

    await waitFor(() => {
      const postCall = fetchMock.mock.calls.find(
        ([url, init]) => url === '/api/lab/inference-profiles' && init?.method === 'POST',
      );
      expect(postCall).toBeDefined();
      expect(JSON.parse(postCall![1]!.body as string)).toEqual({
        name: 'Base local',
        engine: 'transformers',
        kvCacheType: null,
        cudaGraphs: false,
        contextSize: null,
        temperature: null,
        topP: null,
        topK: null,
      });
    });
  });

  it('maps 409 profile_name_taken under the name field and 422 profile_invalid / 404 engine_not_found in form banner', async () => {
    const user = userEvent.setup();
    setupFetchMock(fetchMock, {
      'POST /api/lab/inference-profiles': [
        () =>
          jsonResponse(
            { detail: { code: 'profile_name_taken', message: 'Profile name already exists' } },
            409,
          ),
        () =>
          jsonResponse(
            {
              detail: {
                code: 'profile_invalid',
                message: 'KV cache type q4_0 is not supported.',
              },
            },
            422,
          ),
        () =>
          jsonResponse(
            { detail: { code: 'engine_not_found', message: 'Engine llama.cpp not found' } },
            404,
          ),
      ],
    });

    renderInferenceProfilesPage();
    await user.click(await screen.findByRole('button', { name: /\+ Nuovo profilo/i }));
    await user.type(screen.getByLabelText(/Nome profilo/i), 'Ragionamento veloce');

    // 409 profile_name_taken -> under name field
    await user.click(screen.getByRole('button', { name: 'Salva profilo' }));
    const nameInput = screen.getByLabelText(/Nome profilo/i);
    expect(nameInput).toHaveAttribute('aria-invalid', 'true');
    expect(await screen.findByText(/Esiste già un profilo con questo nome/i)).toBeInTheDocument();

    // 422 profile_invalid -> form alert banner
    await user.click(screen.getByRole('button', { name: 'Salva profilo' }));
    const invalidBanner = await screen.findByRole('alert');
    expect(within(invalidBanner).getByText(/KV cache type q4_0 is not supported\./i)).toBeInTheDocument();

    // 404 engine_not_found -> form alert banner
    await user.click(screen.getByRole('button', { name: 'Salva profilo' }));
    const engineBanner = await screen.findByRole('alert');
    expect(within(engineBanner).getByText('Motore non trovato.')).toBeInTheDocument();
    expect(within(engineBanner).getByText('Engine llama.cpp not found')).toBeInTheDocument();
  });

  it('edits an existing profile and sends PATCH with only changed fields (including explicit null)', async () => {
    const user = userEvent.setup();
    const updatedPrecise = {
      ...PROFILE_PRECISE,
      name: 'Codice ultra preciso',
      topK: null,
    };

    let listCalls = 0;
    setupFetchMock(fetchMock, {
      'GET /api/lab/inference-profiles?limit=20&offset=0': () => {
        listCalls += 1;
        return jsonResponse(
          listCalls === 1
            ? { items: [PROFILE_PRECISE], total: 1 }
            : { items: [updatedPrecise], total: 1 },
        );
      },
      [`PATCH /api/lab/inference-profiles/${PROFILE_PRECISE.id}`]: () =>
        jsonResponse(updatedPrecise, 200),
    });

    renderInferenceProfilesPage();

    const editBtn = await screen.findByRole('button', { name: 'Modifica' });
    await user.click(editBtn);

    expect(
      await screen.findByRole('heading', { name: /Modifica profilo · Codice preciso/i }),
    ).toBeInTheDocument();
    expect(screen.queryByRole('switch', { name: /CUDA graphs/i })).not.toBeInTheDocument();

    const nameInput = screen.getByLabelText(/Nome profilo/i);
    const topKInput = screen.getByLabelText(/Top K/i);
    await user.clear(nameInput);
    await user.type(nameInput, 'Codice ultra preciso');
    await user.clear(topKInput);

    await user.click(screen.getByRole('button', { name: 'Salva modifiche' }));

    await waitFor(() => {
      const patchCall = fetchMock.mock.calls.find(
        ([url, init]) =>
          url === `/api/lab/inference-profiles/${PROFILE_PRECISE.id}` && init?.method === 'PATCH',
      );
      expect(patchCall).toBeDefined();
      expect(JSON.parse(patchCall![1]!.body as string)).toEqual({
        name: 'Codice ultra preciso',
        topK: null,
      });
    });

    expect(await screen.findByText('Codice ultra preciso')).toBeInTheDocument();
  });

  it('opens delete confirmation dialog, cancels on Esc, sends DELETE on confirm, and handles 404', async () => {
    const user = userEvent.setup();
    let listCalls = 0;
    setupFetchMock(fetchMock, {
      'GET /api/lab/inference-profiles?limit=20&offset=0': () => {
        listCalls += 1;
        return jsonResponse(
          listCalls === 1
            ? { items: [PROFILE_FAST, PROFILE_PRECISE], total: 2 }
            : { items: [PROFILE_PRECISE], total: 1 },
        );
      },
      [`DELETE /api/lab/inference-profiles/${PROFILE_FAST.id}`]: [
        () => new Response(null, { status: 204 }),
      ],
      [`DELETE /api/lab/inference-profiles/${PROFILE_PRECISE.id}`]: () =>
        jsonResponse({ detail: { code: 'profile_not_found', message: 'Already deleted' } }, 404),
    });

    renderInferenceProfilesPage();

    const deleteButtons = await screen.findAllByRole('button', { name: 'Elimina' });
    await user.click(deleteButtons[0]!);

    // Dialog open with saved config summary and focus trapped inside dialog
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByText('Eliminare questo profilo di inferenza?')).toBeInTheDocument();
    expect(within(dialog).getByText(/Ragionamento veloce · llama\.cpp/)).toBeInTheDocument();
    expect(
      within(dialog).getByText(/kv=q8_0 · CUDA graphs · ctx=32768 · temp=0\.2 · top_p=0\.9/),
    ).toBeInTheDocument();
    expect(dialog.contains(document.activeElement)).toBe(true);
    await user.tab();
    expect(dialog.contains(document.activeElement)).toBe(true);
    await user.tab();
    expect(dialog.contains(document.activeElement)).toBe(true);
    await user.tab();
    expect(dialog.contains(document.activeElement)).toBe(true);

    // Esc cancels without DELETE
    await user.keyboard('{Escape}');
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(
      fetchMock.mock.calls.some(([, init]) => init?.method === 'DELETE'),
    ).toBe(false);

    // Confirm sends DELETE -> 204
    await user.click(screen.getAllByRole('button', { name: 'Elimina' })[0]!);
    const confirmDialog = await screen.findByRole('dialog');
    await user.click(within(confirmDialog).getByRole('button', { name: 'Elimina profilo' }));

    await waitFor(() => {
      expect(
        fetchMock.mock.calls.some(
          ([url, init]) =>
            url === `/api/lab/inference-profiles/${PROFILE_FAST.id}` && init?.method === 'DELETE',
        ),
      ).toBe(true);
    });
    await waitFor(() => expect(screen.queryByText('Ragionamento veloce')).not.toBeInTheDocument());

    // Confirm on second profile -> 404 handled gracefully
    await user.click(screen.getByRole('button', { name: 'Elimina' }));
    const secondDialog = await screen.findByRole('dialog');
    await user.click(within(secondDialog).getByRole('button', { name: 'Elimina profilo' }));

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(await screen.findByRole('alert')).toHaveTextContent(/non esiste più|non trovato/i);
  });
});
