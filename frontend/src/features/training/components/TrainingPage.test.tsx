import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { clearCsrfToken } from '@/lib/http';
import { I18nProvider, LanguageSwitch } from '@/lib/i18n';
import type { TrainingDataset } from '../schemas';
import { TrainingPage } from './TrainingPage';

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

const MACHINE_LOCAL_ID = '00000000-0000-0000-0000-000000000001';
const MACHINE_REMOTE_ID = '00000000-0000-0000-0000-000000000002';
const DATASET_ID_1 = '22222222-2222-4222-8222-222222222222';
const DATASET_ID_2 = '33333333-3333-4333-8333-333333333333';
const JOB_ID_1 = '55555555-5555-4555-8555-555555555555';
const JOB_ID_2 = '66666666-6666-4666-8666-666666666666';
const RUN_ID_1 = '77777777-7777-4777-8777-777777777777';
const ADAPTER_ARTIFACT_ID = '99999999-9999-4999-8999-999999999999';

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
      id: '11111111-1111-4111-8111-111111111112',
      modelId: 'Qwen/Qwen2.5-0.5B-Instruct',
      fileName: 'qwen.gguf',
      kind: 'file' as const,
      sizeBytes: 500000000,
      sha256: 'b'.repeat(64),
      status: 'succeeded' as const,
    },
  ],
  total: 2,
};

const MACHINES_FIXTURE = {
  items: [
    {
      id: MACHINE_LOCAL_ID,
      name: 'Workstation-GPU',
      isLocal: true,
      status: 'online' as const,
      hardware: {
        os: 'Linux',
        osVersion: '6.8',
        cpuCount: 16,
        ramTotalBytes: 34359738368,
        diskFreeBytes: 120000000000,
        gpus: [
          {
            name: 'NVIDIA RTX 4060',
            vramTotalMb: 8192,
            vramFreeMb: 7500,
          },
        ],
      },
    },
    {
      id: MACHINE_REMOTE_ID,
      name: 'CPU-Node',
      isLocal: false,
      status: 'online' as const,
      hardware: {
        os: 'Linux',
        osVersion: '6.8',
        cpuCount: 8,
        ramTotalBytes: 17179869184,
        diskFreeBytes: 80000000000,
        gpus: [],
      },
    },
  ],
  total: 2,
};

const DATASETS_FIXTURE = {
  items: [
    {
      id: DATASET_ID_1,
      name: 'support-prompts.jsonl',
      format: 'instruction' as const,
      rows: 240,
      sizeBytes: 98304,
      sha256: 'c'.repeat(64),
      createdAt: '2026-12-04T09:15:00Z',
    },
  ],
  total: 1,
};

const ADAPTER_ARTIFACT_FIXTURE = {
  id: ADAPTER_ARTIFACT_ID,
  sourceModel: 'meta-llama/Llama-3.2-1B-Instruct',
  method: 'qlora',
  format: 'adapter',
  recipeHash: 'f'.repeat(32),
  sizeBytes: 33554432,
  sha256: 'd'.repeat(64),
  isFolder: true,
  createdAt: '2026-12-05T12:05:00Z',
};

const RUN_SUCCEEDED_FIXTURE = {
  id: RUN_ID_1,
  jobId: JOB_ID_1,
  baseModel: 'meta-llama/Llama-3.2-1B-Instruct',
  datasetId: DATASET_ID_1,
  machineId: MACHINE_LOCAL_ID,
  params: {
    method: 'qlora' as const,
    rank: 16,
    alpha: 32,
    learningRate: 0.0002,
    epochs: 1,
    batchSize: 4,
    maxSeqLength: 1024,
    maxSteps: 10,
    seed: 42,
  },
  status: 'succeeded' as const,
  errorCode: null,
  message: null,
  createdAt: '2026-12-05T12:00:00Z',
  durationSeconds: 95,
  finalLoss: 0.8421,
  adapterArtifactId: ADAPTER_ARTIFACT_ID,
};

const TRAINING_JOB_FIXTURE = {
  id: JOB_ID_1,
  kind: 'training',
  machineId: MACHINE_LOCAL_ID,
  status: 'queued' as const,
  progress: 0,
  message: null,
  createdAt: '2026-12-05T12:00:00Z',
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
  customHandler?: FetchHandler,
) {
  fetchMock.mockImplementation(async (input, init) => {
    const url = typeof input === 'string' ? input : input.toString();

    if (customHandler) {
      const custom = await customHandler(url, init);
      if (custom) {
        return custom;
      }
    }

    if (url === '/api/auth/csrf') {
      return jsonResponse({ csrfToken: 'test-csrf-token' });
    }
    if (url.startsWith('/api/lab/models/downloads')) {
      return jsonResponse(DOWNLOADS_FIXTURE);
    }
    if (url === '/api/lab/machines') {
      return jsonResponse(MACHINES_FIXTURE);
    }
    if (url.startsWith('/api/lab/training/gate')) {
      const parsed = new URL(url, 'http://localhost');
      const method = parsed.searchParams.get('method');
      const machineId = parsed.searchParams.get('machineId');

      if (machineId === MACHINE_REMOTE_ID) {
        return jsonResponse({
          method,
          allowed: false,
          requiredVramGb: method === 'qlora' ? 6 : 12,
          freeVramGb: null,
          reason: 'No compatible GPU detected on CPU-Node.',
        });
      }
      if (method === 'lora16') {
        return jsonResponse({
          method: 'lora16',
          allowed: false,
          requiredVramGb: 12,
          freeVramGb: 7.3,
          reason: 'Free VRAM 7.3 GB is below 12 GB required for 16-bit LoRA.',
        });
      }
      return jsonResponse({
        method: 'qlora',
        allowed: true,
        requiredVramGb: 6,
        freeVramGb: 7.3,
        reason: null,
      });
    }
    if (url.startsWith('/api/lab/training-datasets') && (init?.method ?? 'GET') === 'GET') {
      return jsonResponse(DATASETS_FIXTURE);
    }
    if (url.startsWith('/api/lab/training-runs/') && (init?.method ?? 'GET') === 'GET') {
      return jsonResponse(RUN_SUCCEEDED_FIXTURE);
    }
    if (url.startsWith('/api/lab/training-runs') && (init?.method ?? 'GET') === 'GET') {
      return jsonResponse({ items: [], total: 0 });
    }
    if (url.startsWith('/api/lab/artifacts')) {
      return jsonResponse({ items: [ADAPTER_ARTIFACT_FIXTURE], total: 1 });
    }
    return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
  });
}

function renderTrainingPage() {
  return render(
    <MemoryRouter initialEntries={['/training']}>
      <I18nProvider>
        <LanguageSwitch />
        <Routes>
          <Route path="/training" element={<TrainingPage />} />
          <Route path="/setup" element={<div>Setup Page</div>} />
          <Route path="/evaluation" element={<div>Evaluation Page</div>} />
          <Route path="/login" element={<h1>Accedi</h1>} />
        </Routes>
      </I18nProvider>
    </MemoryRouter>,
  );
}

describe('TrainingPage (P6.6)', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    localStorage.clear();
    MockEventSource.instances = [];
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
    vi.stubGlobal('EventSource', MockEventSource as unknown as typeof EventSource);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('renders loading, empty states, error banner with retry, and redirects to /login on 401', async () => {
    const user = userEvent.setup();
    let failDownloads = true;

    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'csrf-1' });
      if (url.startsWith('/api/lab/models/downloads')) {
        if (failDownloads) {
          return jsonResponse(
            { detail: { code: 'lab_database_unavailable', message: 'Lab database offline' } },
            503,
          );
        }
        return jsonResponse({ items: [], total: 0 });
      }
      if (url === '/api/lab/machines') return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/training/gate')) {
        return jsonResponse({
          method: 'qlora',
          allowed: false,
          requiredVramGb: 6,
          freeVramGb: null,
          reason: 'No GPU detected.',
        });
      }
      if (url.startsWith('/api/lab/training-datasets')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/training-runs')) return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/artifacts')) return jsonResponse({ items: [], total: 0 });
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    const firstRender = renderTrainingPage();
    expect(screen.getByText('Caricamento modelli, macchine e verifica hardware…')).toBeInTheDocument();

    const alert = await screen.findByRole('alert');
    expect(within(alert).getByText('lab_database_unavailable')).toBeInTheDocument();

    failDownloads = false;
    await user.click(screen.getByRole('button', { name: 'Riprova' }));

    expect(await screen.findByRole('link', { name: /Modelli/i })).toHaveAttribute('href', '/setup');
    expect(screen.getByText(/Nessun dataset importato/i)).toBeInTheDocument();
    expect(screen.getByText(/Nessuna esecuzione di addestramento/i)).toBeInTheDocument();
    firstRender.unmount();

    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url.startsWith('/api/lab/')) {
        return jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in' } }, 401);
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderTrainingPage();
    expect(await screen.findByRole('heading', { name: 'Accedi' })).toBeInTheDocument();
  });

  it('renders hardware gate banner for QLoRA and 16-bit LoRA with VRAM stats and blocked reason, and updates on machine change', async () => {
    const user = userEvent.setup();
    setupFetchMock(fetchMock);

    renderTrainingPage();

    const gateSection = await screen.findByRole('region', { name: /Verifica hardware/i });
    expect(
      await within(gateSection).findByText(
        'Free VRAM 7.3 GB is below 12 GB required for 16-bit LoRA.',
      ),
    ).toBeInTheDocument();
    expect(
      within(gateSection).getByRole('heading', { name: 'QLoRA (4-bit)' }),
    ).toBeInTheDocument();
    expect(
      within(gateSection).getByRole('heading', { name: 'LoRA 16-bit' }),
    ).toBeInTheDocument();

    const machineSelect = within(gateSection).getByLabelText(/Macchina/i);
    await user.selectOptions(machineSelect, MACHINE_REMOTE_ID);

    expect(
      await within(gateSection).findAllByText('No compatible GPU detected on CPU-Node.'),
    ).toHaveLength(2);
  });

  it('validates dataset import locally, imports JSONL with X-CSRF-Token, and displays 413/422 errors', async () => {
    const user = userEvent.setup();
    let datasetsState: TrainingDataset[] = [...DATASETS_FIXTURE.items];
    let importBehavior: 'ok' | '413' | '422' = 'ok';

    setupFetchMock(fetchMock, async (url, init) => {
      if (url.startsWith('/api/lab/training-datasets') && (init?.method ?? 'GET') === 'GET') {
        return jsonResponse({ items: datasetsState, total: datasetsState.length });
      }
      if (url === '/api/lab/training-datasets' && init?.method === 'POST') {
        if (importBehavior === '413') {
          return jsonResponse(
            { detail: { code: 'dataset_too_large', message: 'Dataset exceeds 50 MB limit.' } },
            413,
          );
        }
        if (importBehavior === '422') {
          return jsonResponse(
            {
              detail: {
                code: 'dataset_invalid',
                message: 'Line 4: expected prompt and completion or messages.',
              },
            },
            422,
          );
        }
        const created = {
          id: DATASET_ID_2,
          name: 'custom-chat',
          format: 'chat' as const,
          rows: 48,
          sizeBytes: 12000,
          sha256: 'e'.repeat(64),
          createdAt: '2026-12-05T12:10:00Z',
        };
        datasetsState = [created, ...datasetsState];
        return jsonResponse(created, 201);
      }
      return undefined as unknown as Response;
    });

    renderTrainingPage();

    const datasetsSection = await screen.findByRole('region', { name: /Dataset di addestramento/i });
    expect(within(datasetsSection).getByText('support-prompts.jsonl')).toBeInTheDocument();

    // Submit without choosing a file -> client validation error, no POST sent
    await user.click(within(datasetsSection).getByRole('button', { name: /Importa dataset/i }));
    expect(await within(datasetsSection).findByText(/Seleziona un file JSONL/i)).toBeInTheDocument();
    expect(
      fetchMock.mock.calls.filter(
        ([callUrl, callInit]) =>
          callUrl === '/api/lab/training-datasets' && callInit?.method === 'POST',
      ),
    ).toHaveLength(0);

    // Oversized file (> 50 MB) -> rejected client-side
    const fileInput = within(datasetsSection).getByLabelText(/File JSONL/i);
    const bigFile = new File(['x'], 'huge.jsonl', { type: 'application/jsonl' });
    Object.defineProperty(bigFile, 'size', { value: 51 * 1024 * 1024 });
    await user.upload(fileInput, bigFile);
    await user.click(within(datasetsSection).getByRole('button', { name: /Importa dataset/i }));
    expect(
      await within(datasetsSection).findByText(/Il file supera il limite massimo di 50 MB/i),
    ).toBeInTheDocument();

    // Valid file -> 413 error banner
    const validFile = new File(['{"prompt":"a","completion":"b"}\n'], 'chat.jsonl', {
      type: 'application/jsonl',
    });
    await user.upload(fileInput, validFile);
    await user.type(within(datasetsSection).getByLabelText(/Nome dataset/i), 'custom-chat');

    importBehavior = '413';
    await user.click(within(datasetsSection).getByRole('button', { name: /Importa dataset/i }));
    expect(await within(datasetsSection).findByText('dataset_too_large')).toBeInTheDocument();
    expect(within(datasetsSection).getByText('Dataset exceeds 50 MB limit.')).toBeInTheDocument();

    // 422 dataset_invalid with line number
    importBehavior = '422';
    await user.click(within(datasetsSection).getByRole('button', { name: /Importa dataset/i }));
    expect(await within(datasetsSection).findByText('dataset_invalid')).toBeInTheDocument();
    expect(
      within(datasetsSection).getByText('Line 4: expected prompt and completion or messages.'),
    ).toBeInTheDocument();

    // 201 success
    importBehavior = 'ok';
    await user.click(within(datasetsSection).getByRole('button', { name: /Importa dataset/i }));
    expect(await within(datasetsSection).findAllByText('custom-chat')).not.toHaveLength(0);
  });

  it('validates LoRA/QLoRA hyperparameters via Zod and submits TrainingCreate payload', async () => {
    const user = userEvent.setup();
    let postBehavior: '409' | '422-field' | '202' = '409';

    setupFetchMock(fetchMock, async (url, init) => {
      if (url === '/api/lab/training-runs' && init?.method === 'POST') {
        if (postBehavior === '409') {
          return jsonResponse(
            {
              detail: {
                code: 'training_dependency_missing',
                message: 'bitsandbytes is not installed.',
              },
            },
            409,
          );
        }
        if (postBehavior === '422-field') {
          return jsonResponse(
            {
              detail: [{ loc: ['body', 'learningRate'], msg: 'Must be <= 1' }],
            },
            422,
          );
        }
        return jsonResponse(TRAINING_JOB_FIXTURE, 202);
      }
      return undefined as unknown as Response;
    });

    renderTrainingPage();

    const formSection = await screen.findByRole('region', { name: /Nuovo addestramento/i });
    const rankInput = within(formSection).getByLabelText(/Rank/i);
    const alphaInput = within(formSection).getByLabelText(/Alpha/i);

    await user.clear(rankInput);
    await user.type(rankInput, '4');
    await user.clear(alphaInput);
    await user.type(alphaInput, '40');

    await user.click(within(formSection).getByRole('button', { name: /Avvia addestramento/i }));
    expect(await within(formSection).findByText(/8 volte il rank/i)).toBeInTheDocument();
    expect(
      fetchMock.mock.calls.filter(
        ([callUrl, callInit]) =>
          callUrl === '/api/lab/training-runs' && callInit?.method === 'POST',
      ),
    ).toHaveLength(0);

    // Fix alpha and test 409 domain error
    await user.clear(rankInput);
    await user.type(rankInput, '16');
    await user.clear(alphaInput);
    await user.type(alphaInput, '32');

    await user.click(within(formSection).getByRole('button', { name: /Avvia addestramento/i }));
    expect(await within(formSection).findByText('training_dependency_missing')).toBeInTheDocument();
    expect(within(formSection).getByText('bitsandbytes is not installed.')).toBeInTheDocument();

    // Server 422 field error
    postBehavior = '422-field';
    await user.click(within(formSection).getByRole('button', { name: /Avvia addestramento/i }));
    expect(await within(formSection).findByText('Must be <= 1')).toBeInTheDocument();

    // 202 success
    postBehavior = '202';
    const maxStepsInput = within(formSection).getByLabelText(/Max steps/i);
    await user.type(maxStepsInput, '10');
    await user.click(within(formSection).getByRole('button', { name: /Avvia addestramento/i }));

    await waitFor(() => {
      const postCalls = fetchMock.mock.calls.filter(
        ([callUrl, callInit]) =>
          callUrl === '/api/lab/training-runs' && callInit?.method === 'POST',
      );
      expect(postCalls).toHaveLength(3);
      const lastCall = postCalls[2]!;
      const headers = new Headers(lastCall[1]!.headers);
      expect(headers.get('X-CSRF-Token')).toBe('test-csrf-token');
      expect(JSON.parse(lastCall[1]!.body as string)).toEqual({
        baseModel: 'meta-llama/Llama-3.2-1B-Instruct',
        datasetId: DATASET_ID_1,
        machineId: MACHINE_LOCAL_ID,
        method: 'qlora',
        rank: 16,
        alpha: 32,
        learningRate: 0.0002,
        epochs: 1,
        batchSize: 4,
        maxSeqLength: 1024,
        maxSteps: 10,
        seed: 42,
      });
    });
  });

  it('streams live progress and JSON step logs, supports cancel, inspects run detail, and displays adapter artifact', async () => {
    const user = userEvent.setup();
    let runsList = [RUN_SUCCEEDED_FIXTURE];
    let postCount = 0;

    setupFetchMock(fetchMock, async (url, init) => {
      if (url === '/api/lab/training-runs' && init?.method === 'POST') {
        postCount += 1;
        return jsonResponse(
          postCount === 1 ? TRAINING_JOB_FIXTURE : { ...TRAINING_JOB_FIXTURE, id: JOB_ID_2 },
          202,
        );
      }
      if (url.startsWith('/api/lab/training-runs?') && (init?.method ?? 'GET') === 'GET') {
        return jsonResponse({ items: runsList, total: runsList.length });
      }
      if (url === `/api/lab/training-runs/${RUN_ID_1}`) {
        return jsonResponse(RUN_SUCCEEDED_FIXTURE);
      }
      if (url === `/api/lab/jobs/${JOB_ID_1}/cancel` && init?.method === 'POST') {
        return jsonResponse({ ...TRAINING_JOB_FIXTURE, status: 'cancelled' }, 200);
      }
      return undefined as unknown as Response;
    });

    renderTrainingPage();

    // Existing run appears in runs list -> inspect detail & resulting adapter artifact
    const historySection = await screen.findByRole('region', { name: /Cronologia esecuzioni/i });
    expect(within(historySection).getByText('meta-llama/Llama-3.2-1B-Instruct')).toBeInTheDocument();

    await user.click(within(historySection).getByRole('button', { name: /Dettagli/i }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        `/api/lab/training-runs/${RUN_ID_1}`,
        expect.objectContaining({ method: 'GET' }),
      );
    });
    expect(await screen.findByText(ADAPTER_ARTIFACT_ID)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Valutazione/i })).toHaveAttribute('href', '/evaluation');

    // Start a live training job
    const formSection = screen.getByRole('region', { name: /Nuovo addestramento/i });
    await user.click(within(formSection).getByRole('button', { name: /Avvia addestramento/i }));

    await waitFor(() => expect(MockEventSource.instances).toHaveLength(2));
    const source = MockEventSource.instances[1]!;
    expect(source.url).toBe(`/api/lab/jobs/${JOB_ID_1}/stream`);

    act(() => {
      source.emit(
        'status',
        JSON.stringify({ status: 'running', progress: 50, message: 'Step 2 of 4' }),
      );
      source.emit(
        'log',
        JSON.stringify({
          seq: 1,
          line: JSON.stringify({ step: 2, totalSteps: 4, loss: 1.425, learningRate: 0.0002 }),
        }),
      );
    });

    expect(await screen.findByText('50%')).toBeInTheDocument();
    expect(screen.getByText(/Step 2\/4/i)).toBeInTheDocument();

    // Cancel running job
    await user.click(screen.getByRole('button', { name: /Annulla esecuzione/i }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        `/api/lab/jobs/${JOB_ID_1}/cancel`,
        expect.objectContaining({ method: 'POST' }),
      );
    });
    expect(await screen.findByText('Addestramento annullato')).toBeInTheDocument();

    // Verify completed stream updates runs list cleanly on a fresh run
    runsList = [RUN_SUCCEEDED_FIXTURE];
    await user.click(within(formSection).getByRole('button', { name: /Avvia addestramento/i }));
    await waitFor(() => expect(MockEventSource.instances).toHaveLength(3));
    const secondSource = MockEventSource.instances[2]!;

    act(() => {
      secondSource.emit(
        'log',
        JSON.stringify({
          seq: 1,
          line: JSON.stringify({ done: { steps: 4, finalLoss: 0.8421 } }),
        }),
      );
      secondSource.emit(
        'done',
        JSON.stringify({ status: 'succeeded', progress: 100, message: 'Training complete' }),
      );
    });

    expect(await screen.findByText('100%')).toBeInTheDocument();
  });

  it('renders in Italian by default and switches live to English via LanguageSwitch', async () => {
    const user = userEvent.setup();
    setupFetchMock(fetchMock);

    renderTrainingPage();

    expect(
      await screen.findByRole('heading', { name: 'Addestramento LoRA e QLoRA' }),
    ).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/\b(Suite|Fit)\b/);

    await user.click(screen.getByRole('radio', { name: 'EN' }));

    expect(
      await screen.findByRole('heading', { name: 'LoRA and QLoRA Training' }),
    ).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/\b(Suite|Fit)\b/);
  });
});
