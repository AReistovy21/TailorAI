import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '@/features/auth/AuthContext';
import { AuthPage } from '@/features/auth/components/AuthPage';
import { clearCsrfToken } from '@/lib/http';

const USER_FIXTURE = {
  id: '11111111-1111-4111-8111-111111111111',
  email: 'user@tailorai.local',
  createdAt: '2026-11-18T12:00:00Z',
  updatedAt: '2026-11-18T12:00:00Z',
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

function renderAuthPage(
  fetchMock: ReturnType<typeof vi.fn<typeof fetch>>,
  initialPath: '/login' | '/signup' = '/login',
) {
  fetchMock
    .mockResolvedValueOnce(jsonResponse({ csrfToken: 'startup-csrf' }))
    .mockResolvedValueOnce(
      jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401),
    );

  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<AuthPage initialMode="login" />} />
          <Route path="/signup" element={<AuthPage initialMode="signup" />} />
          <Route path="/setup" element={<div>Setup</div>} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  );
}

describe('AuthPage', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('shows Italian validation messages when submitting empty login fields', async () => {
    const user = userEvent.setup();
    renderAuthPage(fetchMock, '/login');

    await user.click(await screen.findByRole('button', { name: 'Accedi' }));

    expect(await screen.findByText("Inserisci l'email.")).toBeInTheDocument();
    expect(screen.getByText('Inserisci la password.')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2); // startup CSRF + GET /api/auth/me
  });

  it('submits LoginRequest payload to /api/auth/login and navigates to /setup on 200', async () => {
    const user = userEvent.setup();
    renderAuthPage(fetchMock, '/login');

    fetchMock
      .mockResolvedValueOnce(jsonResponse(USER_FIXTURE, 200))
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'rotated-csrf' }, 200));

    await user.type(await screen.findByLabelText('Email'), 'user@tailorai.local');
    await user.type(screen.getByLabelText('Password'), 'supersecret');
    await user.click(screen.getByRole('button', { name: 'Accedi' }));

    expect(await screen.findByText('Setup')).toBeInTheDocument();

    const loginCall = fetchMock.mock.calls[2];
    expect(loginCall?.[0]).toBe('/api/auth/login');
    expect(loginCall?.[1]?.body).toBe(
      JSON.stringify({ email: 'user@tailorai.local', password: 'supersecret' }),
    );
  });

  it('displays invalid credentials error on 401', async () => {
    const user = userEvent.setup();
    renderAuthPage(fetchMock, '/login');

    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        { detail: { code: 'invalid_credentials', message: 'Invalid email or password' } },
        401,
      ),
    );

    await user.type(await screen.findByLabelText('Email'), 'user@tailorai.local');
    await user.type(screen.getByLabelText('Password'), 'wrongpass');
    await user.click(screen.getByRole('button', { name: 'Accedi' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Email o password non validi.');
  });

  it('maps 422 validation errors to form fields', async () => {
    const user = userEvent.setup();
    renderAuthPage(fetchMock, '/login');

    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          detail: [{ loc: ['body', 'email'], msg: 'Email non riconosciuta dal server' }],
        },
        422,
      ),
    );

    await user.type(await screen.findByLabelText('Email'), 'user@tailorai.local');
    await user.type(screen.getByLabelText('Password'), 'validpass');
    await user.click(screen.getByRole('button', { name: 'Accedi' }));

    expect(await screen.findByText('Email non riconosciuta dal server')).toBeInTheDocument();
  });

  it('disables submit and shows Retry-After wait on 429 too_many_attempts', async () => {
    const user = userEvent.setup();
    renderAuthPage(fetchMock, '/login');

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

    await user.type(await screen.findByLabelText('Email'), 'user@tailorai.local');
    await user.type(screen.getByLabelText('Password'), 'wrongpass');
    await user.click(screen.getByRole('button', { name: 'Accedi' }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Troppi tentativi falliti. Riprova tra 2 minuti.');
    expect(alert).toHaveTextContent('Attesa residua: 120s');
    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Accedi' })).toBeDisabled();
    });
  });

  it('registers a new user via /signup (POST /api/auth/signup) and navigates to /setup', async () => {
    const user = userEvent.setup();
    renderAuthPage(fetchMock, '/signup');

    fetchMock
      .mockResolvedValueOnce(jsonResponse(USER_FIXTURE, 201))
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'rotated-csrf' }, 200));

    await user.type(await screen.findByLabelText('Email'), 'user@tailorai.local');
    await user.type(screen.getByLabelText('Password'), 'strong-password-1');
    await user.click(screen.getByRole('button', { name: 'Crea account' }));

    expect(await screen.findByText('Setup')).toBeInTheDocument();
    const signupCall = fetchMock.mock.calls[2];
    expect(signupCall?.[0]).toBe('/api/auth/signup');
  });

  it('shows Italian error on 409 email_taken and contains no Fit/Suite wording', async () => {
    const user = userEvent.setup();
    renderAuthPage(fetchMock, '/signup');

    fetchMock.mockResolvedValueOnce(
      jsonResponse({ detail: { code: 'email_taken', message: 'Already exists' } }, 409),
    );

    await user.type(await screen.findByLabelText('Email'), 'user@tailorai.local');
    await user.type(screen.getByLabelText('Password'), 'strong-password-1');
    await user.click(screen.getByRole('button', { name: 'Crea account' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Esiste già un account con questa email.',
    );
    expect(document.body.textContent).not.toMatch(/\b(Suite|Fit)\b/);
  });
});
