import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '@/features/auth/AuthContext';
import { LoginPage } from '@/features/auth/components/LoginPage';
import { clearCsrfToken, refreshCsrfToken } from '@/lib/suite-http';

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

function jsonResponse(
  body: unknown,
  status = 200,
  headers: Record<string, string> = {},
): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', ...headers },
  });
}

function renderLoginPage(fetchMock: ReturnType<typeof vi.fn<typeof fetch>>) {
  fetchMock.mockResolvedValueOnce(
    jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401),
  );

  return render(
    <MemoryRouter initialEntries={['/login']}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/" element={<div>Dashboard Suite</div>} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  );
}

describe('LoginPage', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(async () => {
    clearCsrfToken();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
    fetchMock.mockResolvedValueOnce(jsonResponse({ csrfToken: 'startup-csrf' }));
    await refreshCsrfToken();
    fetchMock.mockReset();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('shows Italian validation messages when submitting empty fields', async () => {
    const user = userEvent.setup();
    renderLoginPage(fetchMock);

    await user.click(await screen.findByRole('button', { name: 'Accedi' }));

    expect(await screen.findByText("Inserisci l'email.")).toBeInTheDocument();
    expect(screen.getByText('Inserisci la password.')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1); // Only initial GET /me
  });

  it('submits LoginRequest payload and navigates to dashboard on 200', async () => {
    const user = userEvent.setup();
    renderLoginPage(fetchMock);

    fetchMock
      .mockResolvedValueOnce(jsonResponse(USER_FIXTURE, 200))
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'rotated-csrf' }, 200));

    await user.type(await screen.findByLabelText('Email'), 'admin@quantlab.io');
    await user.type(screen.getByLabelText('Password'), 'supersecret');
    await user.click(screen.getByRole('button', { name: 'Accedi' }));

    expect(await screen.findByText('Dashboard Suite')).toBeInTheDocument();

    const loginCall = fetchMock.mock.calls[1];
    expect(loginCall?.[0]).toBe('/api/suite/auth/login');
    expect(loginCall?.[1]?.body).toBe(
      JSON.stringify({ email: 'admin@quantlab.io', password: 'supersecret' }),
    );
  });

  it('displays invalid credentials error on 401', async () => {
    const user = userEvent.setup();
    renderLoginPage(fetchMock);

    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        { detail: { code: 'invalid_credentials', message: 'Invalid email or password' } },
        401,
      ),
    );

    await user.type(await screen.findByLabelText('Email'), 'admin@quantlab.io');
    await user.type(screen.getByLabelText('Password'), 'wrongpass');
    await user.click(screen.getByRole('button', { name: 'Accedi' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Email o password non validi.',
    );
  });

  it('maps 422 validation errors to form fields', async () => {
    const user = userEvent.setup();
    renderLoginPage(fetchMock);

    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          detail: [{ loc: ['body', 'email'], msg: 'Email non riconosciuta dal server' }],
        },
        422,
      ),
    );

    await user.type(await screen.findByLabelText('Email'), 'admin@quantlab.io');
    await user.type(screen.getByLabelText('Password'), 'validpass');
    await user.click(screen.getByRole('button', { name: 'Accedi' }));

    expect(await screen.findByText('Email non riconosciuta dal server')).toBeInTheDocument();
  });

  it('disables submit and shows Retry-After wait on 429 too_many_attempts', async () => {
    const user = userEvent.setup();
    renderLoginPage(fetchMock);

    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          detail: {
            code: 'too_many_attempts',
            message: 'Too many failed login attempts, try again later',
          },
        },
        429,
        { 'Retry-After': '120' },
      ),
    );

    await user.type(await screen.findByLabelText('Email'), 'admin@quantlab.io');
    await user.type(screen.getByLabelText('Password'), 'wrongpass');
    await user.click(screen.getByRole('button', { name: 'Accedi' }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Troppi tentativi falliti. Riprova tra 2 minuti.');
    expect(alert).toHaveTextContent('Attesa residua: 120s');
    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Accedi' })).toBeDisabled();
    });
  });
});
