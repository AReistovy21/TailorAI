import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { SuiteProvider } from '@/app/SuiteProvider';
import {
  CSRF_SESSION_ERROR_MESSAGE,
  clearCsrfToken,
  suiteFetch,
} from '@/lib/suite-http';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('SuiteProvider', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('fetches CSRF token on startup and renders children when ready', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ csrfToken: 'startup-csrf' }));

    render(
      <SuiteProvider>
        <div>Contenuto Suite</div>
      </SuiteProvider>,
    );

    expect(screen.getByRole('status')).toHaveTextContent('Inizializzazione sessione…');

    expect(await screen.findByText('Contenuto Suite')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0]?.[0]).toBe('/api/suite/auth/csrf');
    expect(fetchMock.mock.calls[0]?.[1]?.credentials).toBe('include');
  });

  it('shows Italian error state on startup failure and allows retry', async () => {
    const user = userEvent.setup();
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ detail: { code: 'server_error', message: 'err' } }, 500))
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'recovered-csrf' }));

    render(
      <SuiteProvider>
        <div>Contenuto Suite</div>
      </SuiteProvider>,
    );

    expect(await screen.findByRole('alert')).toHaveTextContent(CSRF_SESSION_ERROR_MESSAGE);
    expect(
      screen.getByText('Impossibile inizializzare la protezione della sessione.'),
    ).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Riprova' }));

    expect(await screen.findByText('Contenuto Suite')).toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('displays Italian error banner when a mutation fails csrf_invalid twice and triggers reload', async () => {
    const user = userEvent.setup();
    const onReloadPage = vi.fn();

    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'token-1' }))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'csrf_invalid', message: 'Invalid' } }, 403),
      )
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'token-2' }))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'csrf_invalid', message: 'Still invalid' } }, 403),
      );

    render(
      <SuiteProvider onReloadPage={onReloadPage}>
        <button
          type="button"
          onClick={() => {
            void suiteFetch('/api/suite/roles', { method: 'POST', body: '{}' }).catch(
              () => undefined,
            );
          }}
        >
          Salva ruolo
        </button>
      </SuiteProvider>,
    );

    const button = await screen.findByRole('button', { name: 'Salva ruolo' });
    await user.click(button);

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(CSRF_SESSION_ERROR_MESSAGE);
    });

    await user.click(screen.getByRole('button', { name: 'Ricarica la pagina' }));
    expect(onReloadPage).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole('button', { name: 'Chiudi avviso' }));
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });
});
