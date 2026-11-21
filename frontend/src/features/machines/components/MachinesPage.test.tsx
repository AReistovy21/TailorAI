import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { clearCsrfToken } from '@/lib/http';
import { MachinesPage } from './MachinesPage';

const INSTALLED_ENGINE_FIXTURE = {
  id: 'llama-custom',
  name: 'llama-custom',
  provider: 'local' as const,
  version: 'custom',
  supportedFormats: ['gguf'],
  apiStyle: 'custom' as const,
};

const MACHINE_FIXTURE = {
  id: '00000000-0000-0000-0000-000000000001',
  name: 'workstation-locale',
  isLocal: true,
  status: 'online' as const,
  hardware: {
    os: 'Linux',
    osVersion: '6.8.0-45-generic',
    cpuCount: 16,
    ramTotalBytes: 34359738368,
    diskFreeBytes: 128849018880,
    gpus: [
      {
        name: 'NVIDIA GeForce RTX 4070',
        vramTotalMb: 12288,
        vramFreeMb: 11000,
        memoryBandwidthGbs: 504.2,
        bandwidthSource: 'measured' as const,
      },
      {
        name: 'NVIDIA GeForce GTX 1660',
        vramTotalMb: 6144,
        vramFreeMb: 5400,
        memoryBandwidthGbs: 192.0,
        bandwidthSource: 'lookup' as const,
      },
    ],
  },
};

const REGISTERED_ENGINES_FIXTURE = [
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
  },
  {
    name: 'vllm-custom',
    version: '0.6.3',
    installed: false,
    memoryOverheadBytes: 2147483648,
    weightFormats: ['AWQ', 'GPTQ'],
    kvCacheTypes: ['fp8', 'fp16'],
    minGpuArch: { AWQ: '8.0', GPTQ: '7.5' },
    maxTokenProbabilities: 0,
    supportsToolCalls: false,
  },
];

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

type FetchHandler = (url: string, init?: RequestInit) => Response | Promise<Response>;

function setupImportFetchMock(
  fetchMock: ReturnType<typeof vi.fn<typeof fetch>>,
  overrides: Record<string, FetchHandler | Array<FetchHandler>>,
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
    if (url.startsWith('/api/lab/machines')) {
      return jsonResponse({ items: [], total: 0 }, 200);
    }
    if (url.startsWith('/api/lab/engines')) {
      return jsonResponse({ items: [], total: 0 }, 200);
    }
    return jsonResponse({ detail: { code: 'not_found', message: `Unmocked ${url}` } }, 404);
  });
}

function renderMachinesPage() {
  return render(
    <MemoryRouter initialEntries={['/machines']}>
      <Routes>
        <Route path="/machines" element={<MachinesPage />} />
        <Route path="/login" element={<div>Login page</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('MachinesPage - Import engine', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('fetches installed engines on mount, shows empty state and Import engine button', async () => {
    setupImportFetchMock(fetchMock, {
      '/api/lab/engine-manager/installed': () => jsonResponse({ items: [], total: 0 }, 200),
    });

    renderMachinesPage();

    expect(await screen.findByText('Nessun motore installato.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Import engine' })).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/lab/engine-manager/installed',
      expect.objectContaining({ method: 'GET', credentials: 'include' }),
    );
  });

  it('opens the dialog with name, formats, preset, custom args on custom, multiple file picker, and executable select', async () => {
    const user = userEvent.setup();
    setupImportFetchMock(fetchMock, {
      '/api/lab/engine-manager/installed': () => jsonResponse({ items: [], total: 0 }, 200),
    });

    renderMachinesPage();
    await user.click(await screen.findByRole('button', { name: 'Import engine' }));

    const dialog = screen.getByRole('dialog');
    expect(within(dialog).getByLabelText(/Nome/i)).toBeInTheDocument();

    for (const format of ['gguf', 'safetensors', 'awq', 'gptq']) {
      expect(within(dialog).getByRole('checkbox', { name: format })).toBeInTheDocument();
    }

    const presetSelect = within(dialog).getByLabelText(/Preset/i);
    expect(within(presetSelect).getByRole('option', { name: /llama_cpp/i })).toBeInTheDocument();
    expect(within(presetSelect).getByRole('option', { name: /openai/i })).toBeInTheDocument();
    expect(within(presetSelect).getByRole('option', { name: /custom/i })).toBeInTheDocument();

    expect(within(dialog).queryByLabelText(/Argomenti di avvio/i)).not.toBeInTheDocument();

    await user.selectOptions(presetSelect, 'custom');
    const customArgsInput = within(dialog).getByLabelText(/Argomenti di avvio/i);
    expect(customArgsInput).toBeInTheDocument();
    expect(within(dialog).getByText(/\{model_path\}/)).toBeInTheDocument();
    expect(within(dialog).getByText(/\{port\}/)).toBeInTheDocument();
    expect(within(dialog).getByText(/\{gpu_layers\}/)).toBeInTheDocument();
    expect(within(dialog).getByText(/\{ctx_size\}/)).toBeInTheDocument();

    const fileInput = within(dialog).getByLabelText(/File del motore/i);
    expect(fileInput).toHaveAttribute('multiple');
    expect(within(dialog).getByLabelText(/File eseguibile/i)).toBeInTheDocument();
  });

  it('submits multipart/form-data with repeated fields and X-CSRF-Token, closes dialog on 201 and refreshes installed engines', async () => {
    const user = userEvent.setup();
    setupImportFetchMock(fetchMock, {
      '/api/lab/engine-manager/installed': [
        () => jsonResponse({ items: [], total: 0 }, 200),
        () => jsonResponse({ items: [INSTALLED_ENGINE_FIXTURE], total: 1 }, 200),
      ],
      '/api/auth/csrf': () => jsonResponse({ csrfToken: 'csrf-token-123' }, 200),
      '/api/lab/engine-manager/local/upload': () => jsonResponse(INSTALLED_ENGINE_FIXTURE, 201),
    });

    renderMachinesPage();
    await user.click(await screen.findByRole('button', { name: 'Import engine' }));

    const dialog = screen.getByRole('dialog');
    await user.type(within(dialog).getByLabelText(/Nome/i), 'llama-custom');
    await user.click(within(dialog).getByRole('checkbox', { name: 'gguf' }));
    await user.click(within(dialog).getByRole('checkbox', { name: 'safetensors' }));
    await user.selectOptions(within(dialog).getByLabelText(/Preset/i), 'custom');
    await user.type(
      within(dialog).getByLabelText(/Argomenti di avvio/i),
      '--model {{model_path} --port {{port}',
    );

    const exeFile = new File(['binary'], 'llama-server.exe', {
      type: 'application/octet-stream',
    });
    const dllFile = new File(['lib'], 'ggml.dll', {
      type: 'application/octet-stream',
    });
    await user.upload(within(dialog).getByLabelText(/File del motore/i), [exeFile, dllFile]);
    await user.selectOptions(within(dialog).getByLabelText(/File eseguibile/i), 'llama-server.exe');

    await user.click(within(dialog).getByRole('button', { name: 'Importa' }));

    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    });

    expect(await screen.findByText('llama-custom')).toBeInTheDocument();

    const uploadCall = fetchMock.mock.calls.find(
      ([url]) => url === '/api/lab/engine-manager/local/upload',
    );
    expect(uploadCall).toBeDefined();
    const [, init] = uploadCall!;
    expect(init?.method).toBe('POST');
    expect(init?.credentials).toBe('include');
    const headers = new Headers(init?.headers);
    expect(headers.get('X-CSRF-Token')).toBe('csrf-token-123');
    expect(headers.has('Content-Type')).toBe(false);

    expect(init?.body).toBeInstanceOf(FormData);
    const formData = init?.body as FormData;
    expect(formData.get('name')).toBe('llama-custom');
    expect(formData.get('presetType')).toBe('custom');
    expect(formData.get('executable')).toBe('llama-server.exe');
    expect(formData.getAll('supportedFormats')).toEqual(['gguf', 'safetensors']);
    expect(formData.getAll('customArgs')).toEqual(['--model', '{model_path}', '--port', '{port}']);
    const uploadedFiles = formData.getAll('files') as File[];
    expect(uploadedFiles.map((f) => f.name)).toEqual(['llama-server.exe', 'ggml.dll']);
  });

  it('shows 409 engine_already_installed error message', async () => {
    const user = userEvent.setup();
    setupImportFetchMock(fetchMock, {
      '/api/lab/engine-manager/installed': () => jsonResponse({ items: [], total: 0 }, 200),
      '/api/auth/csrf': () => jsonResponse({ csrfToken: 'csrf-token-123' }, 200),
      '/api/lab/engine-manager/local/upload': () =>
        jsonResponse(
          {
            detail: {
              code: 'engine_already_installed',
              message: 'Un motore con questo nome è già installato.',
            },
          },
          409,
        ),
    });

    renderMachinesPage();
    await user.click(await screen.findByRole('button', { name: 'Import engine' }));

    const dialog = screen.getByRole('dialog');
    await user.type(within(dialog).getByLabelText(/Nome/i), 'llama-custom');
    await user.click(within(dialog).getByRole('checkbox', { name: 'gguf' }));
    const exeFile = new File(['binary'], 'llama-server.exe');
    await user.upload(within(dialog).getByLabelText(/File del motore/i), exeFile);
    await user.selectOptions(within(dialog).getByLabelText(/File eseguibile/i), 'llama-server.exe');
    await user.click(within(dialog).getByRole('button', { name: 'Importa' }));

    expect(
      await within(dialog).findByText('Un motore con questo nome è già installato.'),
    ).toBeInTheDocument();
  });

  it('shows 413 payload too large error message', async () => {
    const user = userEvent.setup();
    setupImportFetchMock(fetchMock, {
      '/api/lab/engine-manager/installed': () => jsonResponse({ items: [], total: 0 }, 200),
      '/api/auth/csrf': () => jsonResponse({ csrfToken: 'csrf-token-123' }, 200),
      '/api/lab/engine-manager/local/upload': () => new Response(null, { status: 413 }),
    });

    renderMachinesPage();
    await user.click(await screen.findByRole('button', { name: 'Import engine' }));

    const dialog = screen.getByRole('dialog');
    await user.type(within(dialog).getByLabelText(/Nome/i), 'huge-engine');
    await user.click(within(dialog).getByRole('checkbox', { name: 'gguf' }));
    const exeFile = new File(['binary'], 'huge.exe');
    await user.upload(within(dialog).getByLabelText(/File del motore/i), exeFile);
    await user.selectOptions(within(dialog).getByLabelText(/File eseguibile/i), 'huge.exe');
    await user.click(within(dialog).getByRole('button', { name: 'Importa' }));

    expect(await within(dialog).findByText(/2 GiB/i)).toBeInTheDocument();
  });

  it.each([
    ['invalid_upload', 'Nessun file valido caricato o eseguibile mancante.'],
    ['invalid_local_engine', 'Eseguibile non avviabile o --host non loopback.'],
  ])('shows 422 %s domain error message', async (code, message) => {
    const user = userEvent.setup();
    setupImportFetchMock(fetchMock, {
      '/api/lab/engine-manager/installed': () => jsonResponse({ items: [], total: 0 }, 200),
      '/api/auth/csrf': () => jsonResponse({ csrfToken: 'csrf-token-123' }, 200),
      '/api/lab/engine-manager/local/upload': () =>
        jsonResponse({ detail: { code, message } }, 422),
    });

    renderMachinesPage();
    await user.click(await screen.findByRole('button', { name: 'Import engine' }));

    const dialog = screen.getByRole('dialog');
    await user.type(within(dialog).getByLabelText(/Nome/i), 'broken-engine');
    await user.click(within(dialog).getByRole('checkbox', { name: 'gguf' }));
    const exeFile = new File(['binary'], 'broken.exe');
    await user.upload(within(dialog).getByLabelText(/File del motore/i), exeFile);
    await user.selectOptions(within(dialog).getByLabelText(/File eseguibile/i), 'broken.exe');
    await user.click(within(dialog).getByRole('button', { name: 'Importa' }));

    expect(await within(dialog).findByText(message)).toBeInTheDocument();
  });

  it('maps 422 validation shape errors to form fields', async () => {
    const user = userEvent.setup();
    setupImportFetchMock(fetchMock, {
      '/api/lab/engine-manager/installed': () => jsonResponse({ items: [], total: 0 }, 200),
      '/api/auth/csrf': () => jsonResponse({ csrfToken: 'csrf-token-123' }, 200),
      '/api/lab/engine-manager/local/upload': () =>
        jsonResponse(
          {
            detail: [{ loc: ['body', 'name'], msg: 'Nome non valido dal server.' }],
          },
          422,
        ),
    });

    renderMachinesPage();
    await user.click(await screen.findByRole('button', { name: 'Import engine' }));

    const dialog = screen.getByRole('dialog');
    await user.type(within(dialog).getByLabelText(/Nome/i), 'bad');
    await user.click(within(dialog).getByRole('checkbox', { name: 'gguf' }));
    const exeFile = new File(['binary'], 'app.exe');
    await user.upload(within(dialog).getByLabelText(/File del motore/i), exeFile);
    await user.selectOptions(within(dialog).getByLabelText(/File eseguibile/i), 'app.exe');
    await user.click(within(dialog).getByRole('button', { name: 'Importa' }));

    expect(await within(dialog).findByText('Nome non valido dal server.')).toBeInTheDocument();
  });

  it('handles 403 error on upload and redirects to /login on 401', async () => {
    const user = userEvent.setup();
    setupImportFetchMock(fetchMock, {
      '/api/lab/engine-manager/installed': () => jsonResponse({ items: [], total: 0 }, 200),
      '/api/auth/csrf': () => jsonResponse({ csrfToken: 'csrf-token-123' }, 200),
      '/api/lab/engine-manager/local/upload': [
        () => jsonResponse({ detail: { code: 'forbidden', message: 'Non hai i permessi.' } }, 403),
        () => jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401),
      ],
    });

    renderMachinesPage();
    await user.click(await screen.findByRole('button', { name: 'Import engine' }));

    const dialog = screen.getByRole('dialog');
    await user.type(within(dialog).getByLabelText(/Nome/i), 'my-engine');
    await user.click(within(dialog).getByRole('checkbox', { name: 'gguf' }));
    const exeFile = new File(['binary'], 'app.exe');
    await user.upload(within(dialog).getByLabelText(/File del motore/i), exeFile);
    await user.selectOptions(within(dialog).getByLabelText(/File eseguibile/i), 'app.exe');
    await user.click(within(dialog).getByRole('button', { name: 'Importa' }));

    expect(await within(dialog).findByText(/Non hai i permessi/i)).toBeInTheDocument();

    await user.click(within(dialog).getByRole('button', { name: 'Importa' }));
    expect(await screen.findByText('Login page')).toBeInTheDocument();
  });
});

describe('MachinesPage - Hardware inventory, registered engines and compatibility', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('shows machines and hardware inventory with measured vs estimated bandwidth', async () => {
    setupImportFetchMock(fetchMock, {
      '/api/lab/machines': () => jsonResponse({ items: [MACHINE_FIXTURE], total: 1 }, 200),
      '/api/lab/engines': () => jsonResponse({ items: [], total: 0 }, 200),
      '/api/lab/engine-manager/installed': () => jsonResponse({ items: [], total: 0 }, 200),
    });

    renderMachinesPage();

    expect(await screen.findByText('workstation-locale')).toBeInTheDocument();
    expect(
      screen.queryByText(/Nessuna macchina visualizzata/i),
    ).not.toBeInTheDocument();
    expect(screen.getByText('Questa macchina')).toBeInTheDocument();
    expect(screen.getByText('Online')).toBeInTheDocument();
    expect(screen.getByText(/Linux 6\.8\.0-45-generic/)).toBeInTheDocument();
    expect(screen.getByText(/16 core/i)).toBeInTheDocument();
    expect(screen.getByText(/32(?:\.|,)0 GiB/)).toBeInTheDocument();
    expect(screen.getByText(/120(?:\.|,)0 GiB/)).toBeInTheDocument();

    expect(screen.getByText('NVIDIA GeForce RTX 4070')).toBeInTheDocument();
    expect(screen.getByText(/504(?:\.|,)2 GB\/s/)).toBeInTheDocument();
    expect(screen.getByText(/Misurata/i)).toBeInTheDocument();

    expect(screen.getByText('NVIDIA GeForce GTX 1660')).toBeInTheDocument();
    expect(screen.getByText(/192(?:\.|,)0 GB\/s/)).toBeInTheDocument();
    expect(screen.getByText(/Stimata \(tabella GPU\)/i)).toBeInTheDocument();

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/lab/machines',
      expect.objectContaining({ method: 'GET', credentials: 'include' }),
    );
  });

  it('handles CPU-only hardware, empty machines list, 403 error with retry, and 401 redirect', async () => {
    const user = userEvent.setup();
    const cpuOnlyMachine = {
      ...MACHINE_FIXTURE,
      hardware: {
        ...MACHINE_FIXTURE.hardware,
        gpus: [],
      },
    };

    setupImportFetchMock(fetchMock, {
      '/api/lab/machines': [
        () => jsonResponse({ items: [cpuOnlyMachine], total: 1 }, 200),
        () => jsonResponse({ items: [], total: 0 }, 200),
        () => jsonResponse({ detail: { code: 'forbidden', message: 'Forbidden' } }, 403),
        () => jsonResponse({ items: [MACHINE_FIXTURE], total: 1 }, 200),
      ],
      '/api/lab/engines': () => jsonResponse({ items: [], total: 0 }, 200),
      '/api/lab/engine-manager/installed': () => jsonResponse({ items: [], total: 0 }, 200),
    });

    renderMachinesPage();
    expect(
      await screen.findByText(/Nessuna GPU rilevata \(modalità solo CPU\)/i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Aggiorna' }));
    expect(await screen.findByText('Nessuna macchina disponibile.')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Aggiorna' }));
    const alert = await screen.findByRole('alert');
    expect(within(alert).getByText(/Non hai i permessi/i)).toBeInTheDocument();

    await user.click(within(alert).getByRole('button', { name: 'Riprova' }));
    expect(await screen.findByText('workstation-locale')).toBeInTheDocument();

    setupImportFetchMock(fetchMock, {
      '/api/lab/machines': () =>
        jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401),
    });
    await user.click(screen.getByRole('button', { name: 'Aggiorna' }));
    expect(await screen.findByText('Login page')).toBeInTheDocument();
  });

  it('fetches registered engines and renders formats, KV cache types, and min GPU arch', async () => {
    setupImportFetchMock(fetchMock, {
      '/api/lab/machines': () => jsonResponse({ items: [MACHINE_FIXTURE], total: 1 }, 200),
      '/api/lab/engines': () =>
        jsonResponse({ items: REGISTERED_ENGINES_FIXTURE, total: 2 }, 200),
      '/api/lab/engine-manager/installed': () => jsonResponse({ items: [], total: 0 }, 200),
    });

    renderMachinesPage();

    expect(await screen.findByText('llama.cpp')).toBeInTheDocument();
    expect(screen.getByText('vllm-custom')).toBeInTheDocument();
    expect(screen.getByText('Installato')).toBeInTheDocument();
    expect(screen.getByText('Solo dichiarato')).toBeInTheDocument();

    for (const fmt of ['F16', 'Q4_K_M', 'Q8_0', 'AWQ', 'GPTQ']) {
      expect(screen.getByText(fmt)).toBeInTheDocument();
    }
    for (const kv of ['f16', 'q8_0', 'fp8', 'fp16']) {
      expect(screen.getByText(kv)).toBeInTheDocument();
    }

    expect(screen.getByText(/AWQ ≥ 8\.0/)).toBeInTheDocument();
    expect(screen.getByText(/GPTQ ≥ 7\.5/)).toBeInTheDocument();
    expect(screen.getByText(/Qualsiasi GPU o CPU/i)).toBeInTheDocument();
    expect(screen.getByText(/Top-128/)).toBeInTheDocument();

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/lab/engines',
      expect.objectContaining({ method: 'GET', credentials: 'include' }),
    );
  });

  it('handles empty registered engines list, error with retry, and 401 redirect', async () => {
    const user = userEvent.setup();
    setupImportFetchMock(fetchMock, {
      '/api/lab/machines': () => jsonResponse({ items: [], total: 0 }, 200),
      '/api/lab/engines': [
        () => jsonResponse({ items: [], total: 0 }, 200),
        () =>
          jsonResponse({ detail: { code: 'machine_not_found', message: 'Macchina assente.' } }, 404),
        () => jsonResponse({ items: [REGISTERED_ENGINES_FIXTURE[0]], total: 1 }, 200),
      ],
      '/api/lab/engine-manager/installed': () => jsonResponse({ items: [], total: 0 }, 200),
    });

    renderMachinesPage();
    expect(await screen.findByText('Nessun motore registrato.')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Aggiorna' }));
    const alert = await screen.findByRole('alert');
    expect(within(alert).getByText('Macchina assente.')).toBeInTheDocument();

    await user.click(within(alert).getByRole('button', { name: 'Riprova' }));
    expect(await screen.findByText('llama.cpp')).toBeInTheDocument();

    setupImportFetchMock(fetchMock, {
      '/api/lab/machines': () => jsonResponse({ items: [], total: 0 }, 200),
      '/api/lab/engines': () =>
        jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401),
    });
    await user.click(screen.getByRole('button', { name: 'Aggiorna' }));
    expect(await screen.findByText('Login page')).toBeInTheDocument();
  });

  it('checks compatibility via GET /api/lab/compatibility and shows blocked options with reason', async () => {
    const user = userEvent.setup();
    setupImportFetchMock(fetchMock, {
      '/api/lab/machines': () => jsonResponse({ items: [MACHINE_FIXTURE], total: 1 }, 200),
      '/api/lab/engines': () =>
        jsonResponse({ items: REGISTERED_ENGINES_FIXTURE, total: 2 }, 200),
      '/api/lab/engine-manager/installed': () => jsonResponse({ items: [], total: 0 }, 200),
      '/api/lab/compatibility?engine=llama.cpp&weightFile=model.safetensors&gpuArch=7.5': () =>
        jsonResponse(
          {
            enabled: false,
            blockedReason: 'The engine does not support the safetensors format.',
            weightFormat: 'safetensors',
          },
          200,
        ),
      '/api/lab/compatibility?engine=vllm-custom&weightFile=model.safetensors&gpuArch=7.5': () =>
        jsonResponse(
          {
            enabled: true,
            blockedReason: null,
            weightFormat: 'safetensors',
          },
          200,
        ),
    });

    renderMachinesPage();
    expect(await screen.findByText('llama.cpp')).toBeInTheDocument();

    await user.type(screen.getByLabelText(/File pesi/i), 'model.safetensors');
    await user.type(screen.getByLabelText(/Architettura GPU CUDA/i), '7.5');
    await user.click(screen.getByRole('button', { name: 'Verifica compatibilità' }));

    expect(
      await screen.findByText('The engine does not support the safetensors format.'),
    ).toBeInTheDocument();
    expect(screen.getByText('Opzione bloccata')).toBeInTheDocument();
    expect(screen.getByText('Compatibile')).toBeInTheDocument();
  });

  it('validates compatibility inputs and handles 422/404 and 401 responses', async () => {
    const user = userEvent.setup();
    setupImportFetchMock(fetchMock, {
      '/api/lab/machines': () => jsonResponse({ items: [MACHINE_FIXTURE], total: 1 }, 200),
      '/api/lab/engines': () =>
        jsonResponse({ items: [REGISTERED_ENGINES_FIXTURE[0]], total: 1 }, 200),
      '/api/lab/engine-manager/installed': () => jsonResponse({ items: [], total: 0 }, 200),
      '/api/lab/compatibility?engine=llama.cpp&weightFile=m.gguf&gpuArch=8.0': [
        () =>
          jsonResponse(
            { detail: { code: 'engine_not_found', message: 'Motore non trovato.' } },
            404,
          ),
        () =>
          jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401),
      ],
    });

    renderMachinesPage();
    expect(await screen.findByText('llama.cpp')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Verifica compatibilità' }));
    expect(
      await screen.findByText(/Inserisci il nome del file pesi/i),
    ).toBeInTheDocument();

    await user.type(screen.getByLabelText(/File pesi/i), 'm.gguf');
    await user.type(screen.getByLabelText(/Architettura GPU CUDA/i), 'ampere');
    await user.click(screen.getByRole('button', { name: 'Verifica compatibilità' }));
    expect(
      await screen.findByText(/compute capability valida/i),
    ).toBeInTheDocument();

    await user.clear(screen.getByLabelText(/Architettura GPU CUDA/i));
    await user.type(screen.getByLabelText(/Architettura GPU CUDA/i), '8.0');
    await user.click(screen.getByRole('button', { name: 'Verifica compatibilità' }));
    expect(await screen.findByText('Motore non trovato.')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Verifica compatibilità' }));
    expect(await screen.findByText('Login page')).toBeInTheDocument();
  });
});
