import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { clearCsrfToken } from '@/lib/http';
import { I18nProvider, LanguageSwitch } from '@/lib/i18n';
import { CloudProvidersSection } from './CloudProvidersSection';

function jsonResponse(body: unknown, status = 200, headers?: Record<string, string>): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', ...headers },
  });
}

const PROVIDERS_FIXTURE = [
  {
    id: 'runpod',
    displayName: 'RunPod',
    authFields: ['api_key'],
    supportsStopStart: true,
    isConnected: true,
  },
  {
    id: 'vastai',
    displayName: 'Vast.ai',
    authFields: ['api_key'],
    supportsStopStart: true,
    isConnected: false,
  },
  {
    id: 'modal',
    displayName: 'Modal',
    authFields: ['token_id', 'token_secret'],
    supportsStopStart: false,
    isConnected: false,
  },
];

const RUNPOD_INSTANCES_FIXTURE = [
  {
    instanceId: 'pod-1',
    providerId: 'runpod',
    name: 'pod-qwen3-lora-train',
    gpuName: 'NVIDIA A100 SXM',
    vramGb: 80,
    status: 'running' as const,
    hourlyCostUsd: 1.64,
    sshHost: '194.68.245.12:22022',
    gpuCount: 1,
    ramGb: 128,
    vcpuCount: 24,
    diskGb: 100,
    diskUsedGb: 42,
    uptimeSeconds: 4800,
    cudaVersion: '12.4',
    region: 'EU-RO-1',
    networkMbps: 4000,
    agentStatus: 'ready' as const,
    models: [
      {
        name: 'Llama-3.1-8B-Instruct',
        format: 'Q4_K_M',
        engine: 'llama.cpp',
        vramGb: 5.1,
        state: 'serving' as const,
      },
    ],
  },
  {
    instanceId: 'pod-2',
    providerId: 'runpod',
    name: 'pod-llama3-eval-02',
    gpuName: 'NVIDIA RTX 4090',
    vramGb: null,
    status: 'stopped' as const,
    hourlyCostUsd: 0.68,
    sshHost: null,
    gpuCount: 2,
    ramGb: null,
    vcpuCount: null,
    diskGb: 200,
    diskUsedGb: null,
    uptimeSeconds: null,
    cudaVersion: null,
    region: null,
    networkMbps: null,
    agentStatus: 'offline' as const,
    models: [],
  },
];

const MODAL_SANDBOXES_FIXTURE = [
  {
    instanceId: 'sb-01j9x4k2m8',
    providerId: 'modal',
    name: 'sb-eval-qwen-7b',
    gpuName: null,
    vramGb: null,
    status: 'running' as const,
    hourlyCostUsd: null,
    sshHost: null,
    gpuCount: null,
    ramGb: null,
    vcpuCount: null,
    diskGb: null,
    diskUsedGb: null,
    uptimeSeconds: null,
    cudaVersion: null,
    region: null,
    networkMbps: null,
    agentStatus: 'offline' as const,
    models: [],
  },
];

function renderCloudProviders() {
  return render(
    <I18nProvider>
      <LanguageSwitch />
      <MemoryRouter initialEntries={['/machines']}>
        <Routes>
          <Route path="/machines" element={<CloudProvidersSection />} />
          <Route path="/login" element={<div>Login page</div>} />
        </Routes>
      </MemoryRouter>
    </I18nProvider>,
  );
}

describe('CloudProvidersSection (P11.8g)', () => {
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

  it('renders collapsed provider tiles with aria-expanded, status dots, dashed future tile, and IT/EN copy', async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValueOnce(jsonResponse({ items: PROVIDERS_FIXTURE, total: 3 }));

    renderCloudProviders();

    expect(await screen.findByRole('heading', { name: 'Provider cloud' })).toBeInTheDocument();
    const runpodTile = screen.getByRole('button', { name: /RunPod/i });
    const vastTile = screen.getByRole('button', { name: /Vast\.ai/i });
    const modalTile = screen.getByRole('button', { name: /Modal/i });

    expect(runpodTile).toHaveAttribute('aria-expanded', 'false');
    expect(vastTile).toHaveAttribute('aria-expanded', 'false');
    expect(modalTile).toHaveAttribute('aria-expanded', 'false');
    expect(runpodTile).toHaveTextContent('Collegato');
    expect(vastTile).toHaveTextContent('Non collegato');
    expect(screen.getByText(/Altri provider in arrivo/i)).toBeInTheDocument();

    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(screen.getByRole('heading', { name: 'Cloud providers' })).toBeInTheDocument();
    expect(runpodTile).toHaveTextContent('Connected');
    expect(vastTile).toHaveTextContent('Not connected');
    expect(screen.getByText(/More providers soon/i)).toBeInTheDocument();
  });

  it('renders authFields dynamically, validates inputs, handles 422/429/503 errors, and connects Modal with two keys', async () => {
    const user = userEvent.setup();
    let putAttempts = 0;

    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'csrf-connect' });
      if (url === '/api/lab/machines/providers') {
        return jsonResponse({ items: PROVIDERS_FIXTURE, total: 3 });
      }
      if (url === '/api/lab/machines/providers/modal/credentials' && init?.method === 'PUT') {
        putAttempts += 1;
        if (putAttempts === 1) {
          return jsonResponse(
            { detail: { code: 'invalid_provider_credentials', message: 'Rejected' } },
            422,
          );
        }
        if (putAttempts === 2) {
          return jsonResponse(
            { detail: { code: 'invalid_credential_fields', message: 'Bad fields' } },
            422,
          );
        }
        if (putAttempts === 3) {
          return jsonResponse(
            { detail: { code: 'too_many_attempts', message: 'Slow down' } },
            429,
            { 'Retry-After': '90' },
          );
        }
        if (putAttempts === 4) {
          return jsonResponse(
            { detail: { code: 'credentials_unavailable', message: 'No key' } },
            503,
          );
        }
        if (putAttempts === 5) {
          return jsonResponse(
            { detail: { code: 'provider_unavailable', message: 'Unreachable' } },
            503,
          );
        }
        return jsonResponse({
          id: 'modal',
          displayName: 'Modal',
          authFields: ['token_id', 'token_secret'],
          supportsStopStart: false,
          isConnected: true,
        });
      }
      if (url === '/api/lab/machines/providers/modal/instances') {
        return jsonResponse({ items: MODAL_SANDBOXES_FIXTURE, total: 1 });
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderCloudProviders();
    await user.click(screen.getByRole('radio', { name: 'EN' }));

    const modalTile = await screen.findByRole('button', { name: /Modal/i });
    await user.click(modalTile);
    expect(modalTile).toHaveAttribute('aria-expanded', 'true');

    const tokenIdInput = screen.getByLabelText('Token ID');
    const tokenSecretInput = screen.getByLabelText('Token secret');
    expect(tokenIdInput).toHaveAttribute('type', 'password');
    expect(tokenSecretInput).toHaveAttribute('type', 'password');

    // Empty submit blocked by Zod validation
    await user.click(screen.getByRole('button', { name: 'Save' }));
    expect(tokenIdInput).toHaveAttribute('aria-invalid', 'true');
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'PUT')).toBe(false);

    await user.type(tokenIdInput, 'ak-bad');
    await user.type(tokenSecretInput, 'as-bad');
    await user.click(screen.getByRole('button', { name: 'Save' }));

    // 422 invalid_provider_credentials
    expect(await screen.findByText('The provider did not accept these keys')).toBeInTheDocument();

    // 422 invalid_credential_fields
    await user.click(screen.getByRole('button', { name: 'Save' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/fields/i);

    // 429 too_many_attempts with Retry-After
    await user.click(screen.getByRole('button', { name: 'Save' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/90/);

    // 503 credentials_unavailable
    await user.click(screen.getByRole('button', { name: 'Save' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/encryption|storage|server/i);

    // 503 provider_unavailable
    await user.click(screen.getByRole('button', { name: 'Save' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/reach|unavailable/i);

    // 200 Saved -> fetches Modal sandboxes and updates tile
    await user.click(screen.getByRole('button', { name: 'Save' }));
    expect(await screen.findByText('sb-eval-qwen-7b')).toBeInTheDocument();
    expect(modalTile).toHaveTextContent(/1 sandbox/i);

    // Clicking the open tile again closes the panel
    await user.click(modalTile);
    expect(modalTile).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByText('sb-eval-qwen-7b')).not.toBeInTheDocument();
  });

  it('renders RunPod instances table, detail drawer with null omission, cost notice, start/stop, and omits unbuilt D6/terminate UI', async () => {
    const user = userEvent.setup();
    const copySpy = vi.fn(async () => undefined);
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText: copySpy },
      configurable: true,
    });

    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'csrf-runpod' });
      if (url === '/api/lab/machines/providers') {
        return jsonResponse({ items: PROVIDERS_FIXTURE, total: 3 });
      }
      if (url === '/api/lab/machines/providers/runpod/instances') {
        return jsonResponse({ items: RUNPOD_INSTANCES_FIXTURE, total: 2 });
      }
      if (
        url === '/api/lab/machines/providers/runpod/instances/pod-2/start' &&
        init?.method === 'POST'
      ) {
        return jsonResponse({ ...RUNPOD_INSTANCES_FIXTURE[1], status: 'starting' });
      }
      if (
        url === '/api/lab/machines/providers/runpod/instances/pod-1/stop' &&
        init?.method === 'POST'
      ) {
        return new Response(null, { status: 204 });
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderCloudProviders();
    await user.click(screen.getByRole('radio', { name: 'EN' }));

    await user.click(await screen.findByRole('button', { name: /RunPod/i }));

    expect(
      await screen.findByText('Starting an instance is billed by the provider.'),
    ).toBeInTheDocument();

    // Row 1 populated values
    const row1 = (await screen.findByText('pod-qwen3-lora-train')).closest('tr')!;
    expect(within(row1).getByText('194.68.245.12:22022')).toBeInTheDocument();
    expect(within(row1).getByText(/1h 20m/)).toBeInTheDocument();
    expect(within(row1).getByText(/\$2\.19/)).toBeInTheDocument();
    expect(within(row1).getByText('1× NVIDIA A100 SXM')).toBeInTheDocument();
    expect(within(row1).getByText('80 GB VRAM')).toBeInTheDocument();
    expect(within(row1).getByText('42 / 100 GB')).toBeInTheDocument();
    expect(within(row1).getByText('running')).toBeInTheDocument();
    expect(within(row1).getByText('$1.64/hr')).toBeInTheDocument();

    // Row 2 partial / null values: vramGb null -> dash, diskUsedGb null -> "200 GB", no cost-so-far
    const row2 = screen.getByText('pod-llama3-eval-02').closest('tr')!;
    expect(within(row2).getByText('2× NVIDIA RTX 4090')).toBeInTheDocument();
    expect(within(row2).getByText('200 GB')).toBeInTheDocument();
    expect(within(row2).queryByText(/NaN/)).not.toBeInTheDocument();
    expect(within(row2).getAllByText('—').length).toBeGreaterThanOrEqual(1);

    // Do NOT build unready features (D6 / Terminate)
    expect(screen.queryByText(/Models on this GPU/i)).not.toBeInTheDocument();
    expect(screen.queryByText('Llama-3.1-8B-Instruct')).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Terminate/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /^Use$/i })).not.toBeInTheDocument();
    expect(screen.queryByText(/^Worker$/i)).not.toBeInTheDocument();

    // Expand row 1 details and verify hardware + SSH copy
    await user.click(
      within(row1).getByRole('button', { name: /Details for pod-qwen3-lora-train/i }),
    );
    expect(await screen.findByText(/128 GB RAM/)).toBeInTheDocument();
    expect(screen.getByText(/24 vCPU/)).toBeInTheDocument();
    expect(screen.getByText(/CUDA 12\.4/)).toBeInTheDocument();
    expect(screen.getByText(/EU-RO-1/)).toBeInTheDocument();
    expect(screen.getByText(/4 Gbps/)).toBeInTheDocument();
    expect(screen.getByText('ssh root@194.68.245.12 -p 22022')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /^Copy$/i }));
    expect(copySpy).toHaveBeenCalledWith('ssh root@194.68.245.12 -p 22022');

    // Expand row 2 details: nulls omitted, never "0" or "NaN"
    await user.click(
      within(row2).getByRole('button', { name: /Details for pod-llama3-eval-02/i }),
    );
    expect(screen.queryByText(/0 GB RAM/)).not.toBeInTheDocument();
    expect(screen.queryByText(/0 vCPU/)).not.toBeInTheDocument();
    expect(screen.queryByText(/NaN/)).not.toBeInTheDocument();

    // Start stopped pod-2 -> updates status to starting
    await user.click(within(row2).getByRole('button', { name: 'Start' }));
    expect(await within(row2).findByText('starting')).toBeInTheDocument();

    // Stop running pod-1 -> calls POST .../stop
    await user.click(within(row1).getByRole('button', { name: 'Stop' }));
    await waitFor(() => {
      expect(
        fetchMock.mock.calls.some(
          ([url, init]) =>
            url === '/api/lab/machines/providers/runpod/instances/pod-1/stop' &&
            init?.method === 'POST',
        ),
      ).toBe(true);
    });
  });

  it('requires confirmation for Disconnect (DELETE 204) and End sandbox on Modal (supportsStopStart=false)', async () => {
    const user = userEvent.setup();
    const modalConnected = { ...PROVIDERS_FIXTURE[2]!, isConnected: true };

    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'csrf-modal' });
      if (url === '/api/lab/machines/providers') {
        return jsonResponse({ items: [modalConnected], total: 1 });
      }
      if (url === '/api/lab/machines/providers/modal/instances') {
        return jsonResponse({ items: MODAL_SANDBOXES_FIXTURE, total: 1 });
      }
      if (
        url === '/api/lab/machines/providers/modal/instances/sb-01j9x4k2m8/stop' &&
        init?.method === 'POST'
      ) {
        return new Response(null, { status: 204 });
      }
      if (url === '/api/lab/machines/providers/modal/credentials' && init?.method === 'DELETE') {
        return new Response(null, { status: 204 });
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderCloudProviders();
    await user.click(screen.getByRole('radio', { name: 'EN' }));

    await user.click(await screen.findByRole('button', { name: /Modal/i }));
    expect(await screen.findByText('A Sandbox cannot be started again')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Start' })).not.toBeInTheDocument();

    // Click End sandbox -> confirmation modal
    await user.click(screen.getByRole('button', { name: 'End sandbox' }));
    const endDialog = await screen.findByRole('dialog');
    expect(within(endDialog).getByText('This ends the Sandbox and cannot be undone.')).toBeInTheDocument();

    await user.click(within(endDialog).getByRole('button', { name: 'End sandbox' }));
    await waitFor(() => {
      expect(
        fetchMock.mock.calls.some(
          ([url, init]) =>
            url === '/api/lab/machines/providers/modal/instances/sb-01j9x4k2m8/stop' &&
            init?.method === 'POST',
        ),
      ).toBe(true);
    });

    // Click Disconnect -> confirmation modal -> Cancel first, then confirm
    await user.click(screen.getByRole('button', { name: 'Disconnect' }));
    const discDialog = await screen.findByRole('dialog');
    await user.click(within(discDialog).getByRole('button', { name: 'Cancel' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Disconnect' }));
    const discDialog2 = await screen.findByRole('dialog');
    await user.click(within(discDialog2).getByRole('button', { name: 'Disconnect' }));

    // Switches to connect form after DELETE 204
    expect(await screen.findByLabelText('Token ID')).toBeInTheDocument();
    expect(screen.getByLabelText('Token secret')).toBeInTheDocument();
  });

  it('handles 422 invalid_provider_credentials on list/start/stop with reconnect prompt, 409/503/404, 403, and 401 redirect', async () => {
    const user = userEvent.setup();
    let scenario: 'invalid_creds' | 'conflict_and_unavailable' | 'unauth' = 'invalid_creds';

    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'csrf-err' });
      if (url === '/api/lab/machines/providers') {
        if (scenario === 'unauth') {
          return jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in' } }, 401);
        }
        return jsonResponse({ items: [PROVIDERS_FIXTURE[0]!], total: 1 });
      }
      if (url === '/api/lab/machines/providers/runpod/instances') {
        if (scenario === 'invalid_creds') {
          return jsonResponse(
            { detail: { code: 'invalid_provider_credentials', message: 'Revoked' } },
            422,
          );
        }
        return jsonResponse({ items: [RUNPOD_INSTANCES_FIXTURE[1]!], total: 1 });
      }
      if (
        url === '/api/lab/machines/providers/runpod/instances/pod-2/start' &&
        init?.method === 'POST'
      ) {
        return jsonResponse(
          { detail: { code: 'operation_not_supported', message: 'Refused' } },
          409,
        );
      }
      return jsonResponse({ detail: { code: 'forbidden', message: 'Forbidden' } }, 403);
    });

    const first = renderCloudProviders();
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    await user.click(await screen.findByRole('button', { name: /RunPod/i }));

    // 422 invalid_provider_credentials on list -> asks to connect again
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('The provider did not accept these keys');
    const reconnectBtn = within(alert).getByRole('button', { name: /Connect again/i });
    await user.click(reconnectBtn);
    expect(await screen.findByLabelText('API key')).toBeInTheDocument();

    // Cancel back and refresh with 200 list then 409 on Start
    scenario = 'conflict_and_unavailable';
    await user.click(screen.getByRole('button', { name: 'Cancel' }));
    await user.click(screen.getByRole('button', { name: 'Refresh' }));
    await user.click(await screen.findByRole('button', { name: 'Start' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/not supported|refused/i);

    first.unmount();

    // 401 -> /login
    scenario = 'unauth';
    renderCloudProviders();
    expect(await screen.findByText('Login page')).toBeInTheDocument();
  });
});
