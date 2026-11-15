import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { SuiteRoutes } from '@/app/App';
import { AuthProvider } from '@/features/auth/AuthContext';
import { RequireAuth } from '@/features/auth/components/RequireAuth';
import { clearCsrfToken } from '@/lib/suite-http';

const USER_FIXTURE = {
  id: '11111111-1111-4111-8111-111111111111',
  email: 'admin@quantlab.io',
  role: 'admin',
  groups: [],
  permissions: ['users:manage'],
  isActive: true,
  createdAt: '2026-11-15T12:00:00Z',
  updatedAt: '2026-11-15T12:00:00Z',
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('Suite auth routing', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('redirects unauthenticated users from / to /login', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'startup-csrf' }))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401),
      );

    render(
      <MemoryRouter initialEntries={['/']}>
        <SuiteRoutes />
      </MemoryRouter>,
    );

    expect(
      await screen.findByRole('heading', { name: 'Accedi alla Suite' }),
    ).toBeInTheDocument();
  });

  it('renders protected dashboard when authenticated and logs out back to /login', async () => {
    const user = userEvent.setup();
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'startup-csrf' }))
      .mockResolvedValueOnce(jsonResponse(USER_FIXTURE, 200))
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'anon-csrf' }));

    render(
      <MemoryRouter initialEntries={['/']}>
        <SuiteRoutes />
      </MemoryRouter>,
    );

    expect(await screen.findByText('admin@quantlab.io')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Stato esecuzione job' })).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Esci' }));

    expect(
      await screen.findByRole('heading', { name: 'Accedi alla Suite' }),
    ).toBeInTheDocument();
  });

  it('shows 403 forbidden message when user lacks requiredPermission', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ ...USER_FIXTURE, permissions: [] }, 200),
    );

    render(
      <MemoryRouter initialEntries={['/users']}>
        <AuthProvider>
          <Routes>
            <Route element={<RequireAuth requiredPermission="users:manage" />}>
              <Route path="/users" element={<div>Gestione utenti</div>} />
            </Route>
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(
      await screen.findByText('Non hai i permessi per accedere a questa sezione.'),
    ).toBeInTheDocument();
  });
});
