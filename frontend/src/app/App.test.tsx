import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '@/app/App';
import { clearCsrfToken } from '@/lib/http';

function LocationDisplay() {
  const location = useLocation();
  return <div data-testid="app-location">{`${location.pathname}${location.search}`}</div>;
}

const USER_FIXTURE = {
  id: '11111111-1111-4111-8111-111111111111',
  email: 'user@tailorai.local',
  createdAt: '2026-11-18T12:00:00Z',
  updatedAt: '2026-11-18T12:00:00Z',
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('App routing & i18n (P1b.4 + P1c pass 2)', () => {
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

  it('redirects unauthenticated users from /setup to /login', async () => {
    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'startup-csrf' });
      if (url === '/api/auth/me') {
        return jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401);
      }
      if (url === '/api/auth/providers') return jsonResponse({ providers: [] });
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    render(
      <MemoryRouter initialEntries={['/setup']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    expect(await screen.findByRole('heading', { name: 'Accedi' })).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/\b(Suite|Fit)\b/);
  });

  it('redirects unauthenticated users from /machines and /first-answer to /login', async () => {
    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'startup-csrf' });
      if (url === '/api/auth/me') {
        return jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401);
      }
      if (url === '/api/auth/providers') return jsonResponse({ providers: [] });
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    const first = render(
      <MemoryRouter initialEntries={['/machines']}>
        <AppRoutes />
      </MemoryRouter>,
    );
    expect(await screen.findByRole('heading', { name: 'Accedi' })).toBeInTheDocument();
    first.unmount();

    render(
      <MemoryRouter initialEntries={['/first-answer']}>
        <AppRoutes />
      </MemoryRouter>,
    );
    expect(await screen.findByRole('heading', { name: 'Accedi' })).toBeInTheDocument();
  });

  it('redirects unauthenticated users from /settings to /login', async () => {
    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'startup-csrf' });
      if (url === '/api/auth/me') {
        return jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401);
      }
      if (url === '/api/auth/providers') return jsonResponse({ providers: [] });
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    render(
      <MemoryRouter initialEntries={['/settings']}>
        <AppRoutes />
      </MemoryRouter>,
    );
    expect(await screen.findByRole('heading', { name: 'Accedi' })).toBeInTheDocument();
  });

  it('redirects unauthenticated users from /quantization to /login', async () => {
    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'startup-csrf' });
      if (url === '/api/auth/me') {
        return jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401);
      }
      if (url === '/api/auth/providers') return jsonResponse({ providers: [] });
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    render(
      <MemoryRouter initialEntries={['/quantization']}>
        <AppRoutes />
      </MemoryRouter>,
    );
    expect(await screen.findByRole('heading', { name: 'Accedi' })).toBeInTheDocument();
  });

  it('redirects unauthenticated users from /harness, /verification, and /inference-profiles to /login', async () => {
    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'startup-csrf' });
      if (url === '/api/auth/me') {
        return jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401);
      }
      if (url === '/api/auth/providers') return jsonResponse({ providers: [] });
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    for (const path of ['/harness', '/verification', '/inference-profiles']) {
      const view = render(
        <MemoryRouter initialEntries={[path]}>
          <AppRoutes />
        </MemoryRouter>,
      );
      expect(await screen.findByRole('heading', { name: 'Accedi' })).toBeInTheDocument();
      view.unmount();
    }
  });

  it('redirects unauthenticated users from /evaluation to /login', async () => {
    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'startup-csrf' });
      if (url === '/api/auth/me') {
        return jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401);
      }
      if (url === '/api/auth/providers') return jsonResponse({ providers: [] });
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    render(
      <MemoryRouter initialEntries={['/evaluation']}>
        <AppRoutes />
      </MemoryRouter>,
    );
    expect(await screen.findByRole('heading', { name: 'Accedi' })).toBeInTheDocument();
  });

  it('renders /setup in Italian by default with updated sidebar entries, switches language live, navigates, and signs out', async () => {
    const user = userEvent.setup();
    const csrfResponses = [
      jsonResponse({ csrfToken: 'startup-csrf' }),
      jsonResponse({ csrfToken: 'anon-csrf' }),
    ];
    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') {
        return csrfResponses.shift() ?? jsonResponse({ csrfToken: 'anon-csrf' });
      }
      if (url === '/api/auth/me') {
        return jsonResponse(USER_FIXTURE, 200);
      }
      if (url === '/api/auth/providers') {
        return jsonResponse({ providers: [] });
      }
      if (url === '/api/auth/logout') {
        return new Response(null, { status: 204 });
      }
      if (url === '/api/auth/hf-token') {
        return jsonResponse({ isSet: false }, 200);
      }
      if (url.startsWith('/api/lab/')) {
        return jsonResponse({ items: [], total: 0 }, 200);
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    render(
      <MemoryRouter initialEntries={['/setup']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    expect((await screen.findAllByText('user@tailorai.local')).length).toBeGreaterThan(0);
    expect(screen.getByRole('heading', { name: 'Modelli' })).toBeInTheDocument();

    const nav = screen.getByRole('navigation');
    expect(Array.from(nav.querySelectorAll('a')).map((a) => a.textContent)).toEqual([
      'Modelli',
      'Macchine',
      'Quantizzazione',
      'Addestramento',
      'Valutazione',
      'Harness',
      'Impostazioni',
    ]);
    expect(nav).not.toHaveTextContent(/Prima risposta|Verifica|Profili di inferenza/i);

    await user.click(screen.getByRole('link', { name: 'Harness' }));
    expect(await screen.findByRole('heading', { name: 'Harness' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Prova' })).toHaveAttribute('aria-selected', 'true');

    // Switch language in sidebar footer without reload
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(Array.from(nav.querySelectorAll('a')).map((a) => a.textContent)).toEqual([
      'Models',
      'Machines',
      'Quantization',
      'Training',
      'Evaluation',
      'Harness',
      'Settings',
    ]);
    expect(await screen.findByRole('heading', { name: 'First answer' })).toBeInTheDocument();

    await user.click(screen.getByRole('link', { name: 'Settings' }));
    expect(await screen.findByRole('heading', { name: 'Settings' })).toBeInTheDocument();

    await user.click(screen.getByRole('link', { name: 'Machines' }));
    expect(await screen.findByRole('heading', { name: 'Machines' })).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/\b(Suite|Fit)\b/);

    await user.click(screen.getByRole('link', { name: 'Quantization' }));
    expect(await screen.findByRole('heading', { name: 'Quantization' })).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/\b(Suite|Fit)\b/);

    await user.click(screen.getByRole('link', { name: 'Evaluation' }));
    expect(await screen.findByRole('heading', { name: 'Evaluation' })).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/\b(Suite|Fit)\b/);

    await user.click(screen.getAllByRole('button', { name: 'Sign out' })[0]!);
    expect(await screen.findByRole('heading', { name: 'Sign In' })).toBeInTheDocument();
  });

  it('redirects /first-answer to /harness?tab=prova, /verification to /harness?tab=verifica, and /inference-profiles to /settings?section=inference-profiles', async () => {
    function CurrentLocation() {
      const location = useLocation();
      return <div data-testid="app-location">{`${location.pathname}${location.search}`}</div>;
    }

    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'startup-csrf' });
      if (url === '/api/auth/me') return jsonResponse(USER_FIXTURE, 200);
      if (url === '/api/auth/providers') return jsonResponse({ providers: [] });
      if (url.startsWith('/api/lab/sandbox')) {
        return jsonResponse({
          available: true,
          runtime: 'podman',
          imagePresent: true,
          rootless: true,
          reason: null,
        });
      }
      if (url.startsWith('/api/lab/')) {
        return jsonResponse({ items: [], total: 0 }, 200);
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    const firstAnswerView = render(
      <MemoryRouter initialEntries={['/first-answer']}>
        <CurrentLocation />
        <AppRoutes />
      </MemoryRouter>,
    );
    expect(await screen.findByRole('heading', { name: 'Harness' })).toBeInTheDocument();
    expect(screen.getByTestId('app-location')).toHaveTextContent('/harness?tab=prova');
    expect(screen.getByRole('tab', { name: 'Prova' })).toHaveAttribute('aria-selected', 'true');
    expect(await screen.findByRole('heading', { name: 'Prima risposta' })).toBeInTheDocument();
    firstAnswerView.unmount();

    const verificationView = render(
      <MemoryRouter initialEntries={['/verification']}>
        <CurrentLocation />
        <AppRoutes />
      </MemoryRouter>,
    );
    expect(
      await screen.findByRole('heading', { name: 'Verifica e generazione controllata' }),
    ).toBeInTheDocument();
    expect(screen.getByTestId('app-location')).toHaveTextContent('/harness?tab=verifica');
    expect(screen.getByRole('tab', { name: 'Verifica' })).toHaveAttribute('aria-selected', 'true');
    verificationView.unmount();

    render(
      <MemoryRouter initialEntries={['/inference-profiles']}>
        <CurrentLocation />
        <AppRoutes />
      </MemoryRouter>,
    );
    expect(
      await screen.findByRole('heading', { name: 'Profili di inferenza' }),
    ).toBeInTheDocument();
    expect(screen.getByTestId('app-location')).toHaveTextContent(
      '/settings?section=inference-profiles',
    );
    expect(screen.getByRole('tab', { name: 'Profili di inferenza' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
  });

  it('omits Analisi layer from sidebar nav and redirects /layers to /quantization?tab=layers (P5.5 follow-up)', async () => {
    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') {
        return jsonResponse({ csrfToken: 'startup-csrf' });
      }
      if (url === '/api/auth/me') {
        return jsonResponse(USER_FIXTURE, 200);
      }
      if (url === '/api/auth/providers') {
        return jsonResponse({ providers: [] });
      }
      if (url.startsWith('/api/lab/')) {
        return jsonResponse({ items: [], total: 0 }, 200);
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    render(
      <MemoryRouter initialEntries={['/layers']}>
        <LocationDisplay />
        <AppRoutes />
      </MemoryRouter>,
    );

    const nav = await screen.findByRole('navigation', { name: /Navigazione principale/i });
    expect(nav).not.toHaveTextContent(/Analisi layer/i);
    expect(nav.querySelector('a[href="/layers"]')).toBeNull();
    await waitFor(() => {
      expect(screen.getByTestId('app-location')).toHaveTextContent('/quantization?tab=layers');
    });
    expect(await screen.findByRole('tab', { name: 'Analisi layer' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    expect(await screen.findByRole('heading', { name: /1\. Set di calibrazione/i })).toBeInTheDocument();
  });
});
