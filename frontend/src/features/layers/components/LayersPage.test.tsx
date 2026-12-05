import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { clearCsrfToken } from '@/lib/http';
import { I18nProvider, LanguageSwitch } from '@/lib/i18n';
import { LayersPage } from './LayersPage';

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

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

const CALIBRATION_SET_1 = {
  id: '11111111-1111-4111-8111-111111111111',
  profile: 'programmer' as const,
  name: 'programmer-70-abc123',
  sha256: 'a'.repeat(64),
  domainShare: 0.7,
  createdAt: '2026-12-04T10:00:00Z',
};

const CALIBRATION_SET_2 = {
  id: '11111111-1111-4111-8111-111111111112',
  profile: 'finance' as const,
  name: 'finance-80-def456',
  sha256: 'b'.repeat(64),
  domainShare: 0.8,
  createdAt: '2026-12-04T10:30:00Z',
};

const FOLDER_ARTIFACT = {
  id: '33333333-3333-4333-8333-333333333333',
  sourceModel: 'meta-llama/Llama-3.2-1B-Instruct',
  method: 'fp8',
  format: 'fp8',
  recipeHash: '1234567890abcdef1234567890abcdef',
  sizeBytes: 1200000000,
  sha256: 'c'.repeat(64),
  isFolder: true,
  createdAt: '2026-12-01T10:00:00Z',
};

const ANALYSIS_FIXTURE = {
  id: '22222222-2222-4222-8222-222222222222',
  artifactId: FOLDER_ARTIFACT.id,
  calibrationSetId: CALIBRATION_SET_1.id,
  tokens: 2048,
  layers: [
    { layer: 0, contribution: 0.82, expertFrequency: null },
    { layer: 1, contribution: 0.14, expertFrequency: [0.65, 0.35] },
    { layer: 2, contribution: 0.41, expertFrequency: [0.45, 0.55] },
    { layer: 3, contribution: 0.79, expertFrequency: null },
  ],
  configHash: 'd'.repeat(64),
  createdAt: '2026-12-04T11:00:00Z',
};

const MIXED_PLAN_FIXTURE = {
  analysisId: ANALYSIS_FIXTURE.id,
  layers: 4,
  baseBits: 4,
  tensorOverrides: {
    '^token_embd\\.weight$': 8,
    '^output\\.weight$': 8,
    '^blk\\.1\\.(?!attn_(v|output)\\.).*$': 3,
  },
  rules: [
    { pattern: '^token_embd\\.weight$', bits: 8, reason: 'sensitive' as const, layer: null },
    { pattern: '^output\\.weight$', bits: 8, reason: 'sensitive' as const, layer: null },
    {
      pattern: '^blk\\.1\\.(?!attn_(v|output)\\.).*$',
      bits: 3,
      reason: 'low_contribution' as const,
      layer: 1,
    },
  ],
  estimatedBitsPerWeight: 4.18,
};

const DOWNLOADS_FIXTURE = {
  items: [
    {
      id: '55555555-5555-4555-8555-555555555555',
      modelId: 'meta-llama/Llama-3.2-1B-Instruct',
      fileName: '',
      kind: 'folder' as const,
      sizeBytes: 2400000000,
      sha256: 'e'.repeat(64),
      status: 'succeeded' as const,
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
      weightFormats: ['Q4_K_M', 'Q8_0'],
      kvCacheTypes: ['f16'],
      minGpuArch: {},
      maxTokenProbabilities: 0,
      supportsToolCalls: false,
      cudaGraphs: false,
    },
  ],
  total: 1,
};

const MACHINES_FIXTURE = {
  items: [
    {
      id: '00000000-0000-0000-0000-000000000001',
      name: 'Local',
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

const GGUF_OPTIONS_FIXTURE = {
  items: [
    {
      method: 'gguf',
      label: 'GGUF',
      output: 'file' as const,
      format: 'Q4_K_M',
      enabled: true,
      blockedReason: null,
      calibration: 'optional' as const,
      typicalSeconds: 45,
    },
  ],
};

function renderPage() {
  return render(
    <I18nProvider>
      <MemoryRouter initialEntries={['/layers']}>
        <LanguageSwitch />
        <Routes>
          <Route path="/layers" element={<LayersPage />} />
          <Route path="/login" element={<h1>Sign In Route</h1>} />
          <Route path="/quantization" element={<h1>Quantization Route</h1>} />
        </Routes>
      </MemoryRouter>
    </I18nProvider>,
  );
}

describe('LayersPage (P5.5)', () => {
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

  it('shows loading state and then empty states when calibration sets, artifacts, and analyses are empty', async () => {
    let resolveCalibration!: (value: Response) => void;
    const pendingCalibration = new Promise<Response>((resolve) => {
      resolveCalibration = resolve;
    });

    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url.startsWith('/api/lab/calibration-sets')) {
        return pendingCalibration;
      }
      if (url.startsWith('/api/lab/artifacts')) {
        return jsonResponse({ items: [], total: 0 }, 200);
      }
      if (url.startsWith('/api/lab/layer-analyses')) {
        return jsonResponse({ items: [], total: 0 }, 200);
      }
      if (url.startsWith('/api/lab/models/downloads')) {
        return jsonResponse({ items: [], total: 0 }, 200);
      }
      if (url.startsWith('/api/lab/engines')) {
        return jsonResponse({ items: [], total: 0 }, 200);
      }
      if (url.startsWith('/api/lab/machines')) {
        return jsonResponse({ items: [], total: 0 }, 200);
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderPage();

    expect(screen.getByText(/Caricamento set di calibrazione/i)).toBeInTheDocument();

    resolveCalibration(jsonResponse({ items: [], total: 0 }, 200));

    expect(await screen.findByText(/Nessun set di calibrazione/i)).toBeInTheDocument();
    expect(screen.getByText(/Nessuna analisi dei layer disponibile/i)).toBeInTheDocument();
  });

  it('validates calibration form and creates a calibration set with CSRF token, switching to English live', async () => {
    const user = userEvent.setup();
    const sets: Array<typeof CALIBRATION_SET_1 | typeof CALIBRATION_SET_2> = [CALIBRATION_SET_1];

    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') {
        return jsonResponse({ csrfToken: 'csrf-cal' }, 200);
      }
      if (url.startsWith('/api/lab/calibration-sets') && init?.method === 'POST') {
        sets.unshift(CALIBRATION_SET_2);
        return jsonResponse(CALIBRATION_SET_2, 201);
      }
      if (url.startsWith('/api/lab/calibration-sets')) {
        return jsonResponse({ items: [...sets], total: sets.length }, 200);
      }
      if (url.startsWith('/api/lab/artifacts')) {
        return jsonResponse({ items: [FOLDER_ARTIFACT], total: 1 }, 200);
      }
      if (url.startsWith('/api/lab/layer-analyses')) {
        return jsonResponse({ items: [], total: 0 }, 200);
      }
      if (url.startsWith('/api/lab/models/downloads')) {
        return jsonResponse(DOWNLOADS_FIXTURE, 200);
      }
      if (url.startsWith('/api/lab/engines')) {
        return jsonResponse(ENGINES_FIXTURE, 200);
      }
      if (url.startsWith('/api/lab/machines')) {
        return jsonResponse(MACHINES_FIXTURE, 200);
      }
      if (url.startsWith('/api/lab/quantizations/options')) {
        return jsonResponse(GGUF_OPTIONS_FIXTURE, 200);
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderPage();

    expect(await screen.findByText('programmer-70-abc123')).toBeInTheDocument();

    // Switch to English via LanguageSwitch
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(screen.getByRole('heading', { name: /Layer Analysis & Mixed Precision/i })).toBeInTheDocument();

    // Invalid domainShare (> 1) triggers client-side Zod validation
    const shareInput = screen.getByLabelText(/Domain share/i);
    await user.clear(shareInput);
    await user.type(shareInput, '1.5');
    await user.click(screen.getByRole('button', { name: /Create Calibration Set/i }));

    expect(await screen.findByText(/between 0 and 1/i)).toBeInTheDocument();
    expect(
      fetchMock.mock.calls.some(([url, init]) => url === '/api/lab/calibration-sets' && init?.method === 'POST'),
    ).toBe(false);

    // Valid submit
    await user.clear(shareInput);
    await user.type(shareInput, '0.8');
    await user.selectOptions(screen.getByLabelText(/Profile/i), 'finance');
    await user.click(screen.getByRole('button', { name: /Create Calibration Set/i }));

    expect(await screen.findByText('finance-80-def456')).toBeInTheDocument();
  });

  it('starts a layer analysis job, streams progress via EventSource, and renders chart and table with MoE shares', async () => {
    const user = userEvent.setup();
    const analyses: Array<typeof ANALYSIS_FIXTURE> = [];

    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') {
        return jsonResponse({ csrfToken: 'csrf-run' }, 200);
      }
      if (url.startsWith('/api/lab/calibration-sets')) {
        return jsonResponse({ items: [CALIBRATION_SET_1], total: 1 }, 200);
      }
      if (url.startsWith('/api/lab/artifacts')) {
        return jsonResponse({ items: [FOLDER_ARTIFACT], total: 1 }, 200);
      }
      if (url === '/api/lab/layer-analyses' && init?.method === 'POST') {
        analyses.push(ANALYSIS_FIXTURE);
        return jsonResponse(
          {
            id: '66666666-6666-4666-8666-666666666666',
            kind: 'layer_analysis',
            machineId: MACHINES_FIXTURE.items[0].id,
            status: 'queued',
            progress: 0,
            message: null,
            createdAt: '2026-12-04T11:55:00Z',
          },
          202,
        );
      }
      if (url === `/api/lab/layer-analyses/${ANALYSIS_FIXTURE.id}`) {
        return jsonResponse(ANALYSIS_FIXTURE, 200);
      }
      if (url.startsWith('/api/lab/layer-analyses')) {
        return jsonResponse({ items: [...analyses], total: analyses.length }, 200);
      }
      if (url.startsWith('/api/lab/models/downloads')) {
        return jsonResponse(DOWNLOADS_FIXTURE, 200);
      }
      if (url.startsWith('/api/lab/engines')) {
        return jsonResponse(ENGINES_FIXTURE, 200);
      }
      if (url.startsWith('/api/lab/machines')) {
        return jsonResponse(MACHINES_FIXTURE, 200);
      }
      if (url.startsWith('/api/lab/quantizations/options')) {
        return jsonResponse(GGUF_OPTIONS_FIXTURE, 200);
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderPage();
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    await screen.findByText('programmer-70-abc123');

    // Client validation on invalid maxTokens
    const maxTokensInput = screen.getByLabelText(/Max tokens/i);
    await user.type(maxTokensInput, '9000');
    await user.click(screen.getByRole('button', { name: /Start Layer Analysis/i }));
    expect(await screen.findByText(/between 1 and 8192/i)).toBeInTheDocument();

    // Valid submit
    await user.clear(maxTokensInput);
    await user.type(maxTokensInput, '2048');
    await user.click(screen.getByRole('button', { name: /Start Layer Analysis/i }));

    await waitFor(() => {
      expect(MockEventSource.instances).toHaveLength(1);
    });

    const sse = MockEventSource.instances[0]!;
    expect(sse.url).toBe('/api/lab/jobs/66666666-6666-4666-8666-666666666666/stream');

    act(() => {
      sse.emit(
        'status',
        JSON.stringify({ status: 'running', progress: 50, message: 'Running forward hooks' }),
      );
    });
    expect(await screen.findByText('50%')).toBeInTheDocument();

    act(() => {
      sse.emit(
        'done',
        JSON.stringify({ status: 'succeeded', progress: 100, message: 'Done' }),
      );
    });

    // Chart and table appear with layer data & MoE expert shares
    expect(await screen.findByRole('img', { name: /Layer contribution chart/i })).toBeInTheDocument();
    const table = screen.getByRole('table', { name: /Per-layer contribution/i });
    expect(within(table).getByText('0.8200')).toBeInTheDocument();
    expect(within(table).getByText('0.1400')).toBeInTheDocument();
    expect(within(table).getByText(/65%/)).toBeInTheDocument();
  });

  it('surfaces domain error {detail:{code,message}} when starting analysis fails with 409 analysis_unsupported', async () => {
    const user = userEvent.setup();

    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') {
        return jsonResponse({ csrfToken: 'csrf-err' }, 200);
      }
      if (url.startsWith('/api/lab/calibration-sets')) {
        return jsonResponse({ items: [CALIBRATION_SET_1], total: 1 }, 200);
      }
      if (url.startsWith('/api/lab/artifacts')) {
        return jsonResponse({ items: [FOLDER_ARTIFACT], total: 1 }, 200);
      }
      if (url === '/api/lab/layer-analyses' && init?.method === 'POST') {
        return jsonResponse(
          {
            detail: {
              code: 'analysis_unsupported',
              message: 'Not a transformers folder artifact.',
            },
          },
          409,
        );
      }
      if (url.startsWith('/api/lab/layer-analyses')) {
        return jsonResponse({ items: [], total: 0 }, 200);
      }
      if (url.startsWith('/api/lab/models/downloads')) {
        return jsonResponse(DOWNLOADS_FIXTURE, 200);
      }
      if (url.startsWith('/api/lab/engines')) {
        return jsonResponse(ENGINES_FIXTURE, 200);
      }
      if (url.startsWith('/api/lab/machines')) {
        return jsonResponse(MACHINES_FIXTURE, 200);
      }
      if (url.startsWith('/api/lab/quantizations/options')) {
        return jsonResponse(GGUF_OPTIONS_FIXTURE, 200);
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderPage();
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    await screen.findByText('programmer-70-abc123');

    await user.click(screen.getByRole('button', { name: /Start Layer Analysis/i }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('analysis_unsupported');
  });

  it('previews mixed precision plan, allows picking tensors/bits, and starts GGUF quantization with tensorOverrides', async () => {
    const user = userEvent.setup();

    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') {
        return jsonResponse({ csrfToken: 'csrf-mix' }, 200);
      }
      if (url.startsWith('/api/lab/calibration-sets')) {
        return jsonResponse({ items: [CALIBRATION_SET_1], total: 1 }, 200);
      }
      if (url.startsWith('/api/lab/artifacts')) {
        return jsonResponse({ items: [FOLDER_ARTIFACT], total: 1 }, 200);
      }
      if (url === `/api/lab/layer-analyses/${ANALYSIS_FIXTURE.id}`) {
        return jsonResponse(ANALYSIS_FIXTURE, 200);
      }
      if (url.startsWith('/api/lab/layer-analyses')) {
        return jsonResponse({ items: [ANALYSIS_FIXTURE], total: 1 }, 200);
      }
      if (url === '/api/lab/mixed-plans' && init?.method === 'POST') {
        return jsonResponse(MIXED_PLAN_FIXTURE, 200);
      }
      if (url === '/api/lab/quantizations' && init?.method === 'POST') {
        return jsonResponse(
          {
            id: '77777777-7777-4777-8777-777777777777',
            kind: 'quantization',
            machineId: MACHINES_FIXTURE.items[0].id,
            status: 'queued',
            progress: 0,
            message: null,
            createdAt: '2026-12-04T12:10:00Z',
          },
          202,
        );
      }
      if (url.startsWith('/api/lab/models/downloads')) {
        return jsonResponse(DOWNLOADS_FIXTURE, 200);
      }
      if (url.startsWith('/api/lab/engines')) {
        return jsonResponse(ENGINES_FIXTURE, 200);
      }
      if (url.startsWith('/api/lab/machines')) {
        return jsonResponse(MACHINES_FIXTURE, 200);
      }
      if (url.startsWith('/api/lab/quantizations/options')) {
        return jsonResponse(GGUF_OPTIONS_FIXTURE, 200);
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderPage();
    await user.click(screen.getByRole('radio', { name: 'EN' }));

    await screen.findByRole('img', { name: /Layer contribution chart/i });

    // Generate preview plan
    await user.click(screen.getByRole('button', { name: /Preview Mixed Plan/i }));

    expect(await screen.findByText('4.18')).toBeInTheDocument();
    expect(screen.getByText('^token_embd\\.weight$')).toBeInTheDocument();

    // Uncheck ^output\.weight$ and change blk.1 bits from 3 to 2
    const outputCheckbox = screen.getByRole('checkbox', {
      name: /\^output\\\.weight\$/i,
    });
    await user.click(outputCheckbox);

    const lowRuleSelect = screen.getByRole('combobox', {
      name: /Bits for \^blk\\\.1/i,
    });
    await user.selectOptions(lowRuleSelect, '2');

    // Start mixed quantization
    await user.click(screen.getByRole('button', { name: /Start Mixed Quantization/i }));

    await waitFor(() => {
      const quantCall = fetchMock.mock.calls.find(
        ([url, init]) => url === '/api/lab/quantizations' && init?.method === 'POST',
      );
      expect(quantCall).toBeDefined();
      const body = JSON.parse(String(quantCall?.[1]?.body));
      expect(body.method).toBe('gguf');
      expect(body.format).toBe('Q4_K_M');
      expect(body.tensorOverrides).toEqual({
        '^token_embd\\.weight$': 8,
        '^blk\\.1\\.(?!attn_(v|output)\\.).*$': 2,
      });
    });

    expect(MockEventSource.instances.some((s) => s.url.includes('77777777-7777-4777-8777-777777777777'))).toBe(true);
  });
});
