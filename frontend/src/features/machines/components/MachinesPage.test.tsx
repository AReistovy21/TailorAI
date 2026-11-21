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

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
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
    fetchMock.mockResolvedValueOnce(jsonResponse({ items: [], total: 0 }, 200));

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
    fetchMock.mockResolvedValueOnce(jsonResponse({ items: [], total: 0 }, 200));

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
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ items: [], total: 0 }, 200))
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-token-123' }, 200))
      .mockResolvedValueOnce(jsonResponse(INSTALLED_ENGINE_FIXTURE, 201))
      .mockResolvedValueOnce(
        jsonResponse({ items: [INSTALLED_ENGINE_FIXTURE], total: 1 }, 200),
      );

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
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ items: [], total: 0 }, 200))
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-token-123' }, 200))
      .mockResolvedValueOnce(
        jsonResponse(
          {
            detail: {
              code: 'engine_already_installed',
              message: 'Un motore con questo nome è già installato.',
            },
          },
          409,
        ),
      );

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
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ items: [], total: 0 }, 200))
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-token-123' }, 200))
      .mockResolvedValueOnce(new Response(null, { status: 413 }));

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
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ items: [], total: 0 }, 200))
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-token-123' }, 200))
      .mockResolvedValueOnce(jsonResponse({ detail: { code, message } }, 422));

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
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ items: [], total: 0 }, 200))
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-token-123' }, 200))
      .mockResolvedValueOnce(
        jsonResponse(
          {
            detail: [{ loc: ['body', 'name'], msg: 'Nome non valido dal server.' }],
          },
          422,
        ),
      );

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
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ items: [], total: 0 }, 200))
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'csrf-token-123' }, 200))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'forbidden', message: 'Non hai i permessi.' } }, 403),
      );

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

    fetchMock.mockResolvedValueOnce(
      jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401),
    );
    await user.click(within(dialog).getByRole('button', { name: 'Importa' }));
    expect(await screen.findByText('Login page')).toBeInTheDocument();
  });
});
