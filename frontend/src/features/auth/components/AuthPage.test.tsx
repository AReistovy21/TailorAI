import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '@/features/auth/AuthContext';
import { AuthPage } from '@/features/auth/components/AuthPage';
import { RequireAuth } from '@/features/auth/components/RequireAuth';
import { clearCsrfToken } from '@/lib/http';
import { I18nProvider } from '@/lib/i18n';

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

function LocationProbe() {
  const location = useLocation();
  return <div data-testid="location-probe">{`${location.pathname}${location.search}`}</div>;
}

function VerifyStateProbe() {
  const location = useLocation();
  const state = location.state as { email?: string; codeSentAt?: number } | null;
  return (
    <div>
      <span>Verify email screen</span>
      <span data-testid="verify-state-email">{state?.email ?? ''}</span>
      <span data-testid="verify-state-sent">{typeof state?.codeSentAt === 'number' ? 'yes' : 'no'}</span>
    </div>
  );
}

function renderAuthPage(
  fetchMock: ReturnType<typeof vi.fn<typeof fetch>>,
  initialEntry: string = '/login',
  providers: Array<'google' | 'github'> = ['github', 'google'],
) {
  fetchMock.mockImplementation(async (input) => {
    const url = typeof input === 'string' ? input : input.toString();
    if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'startup-csrf' });
    if (url === '/api/auth/me') {
      return jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401);
    }
    if (url === '/api/auth/providers') return jsonResponse({ providers });
    return jsonResponse({ detail: { code: 'not_found', message: `Unmocked ${url}` } }, 404);
  });

  return render(
    <I18nProvider>
      <MemoryRouter initialEntries={[initialEntry]}>
        <AuthProvider>
          <LocationProbe />
          <Routes>
            <Route path="/login" element={<AuthPage initialMode="login" />} />
            <Route path="/signup" element={<AuthPage initialMode="signup" />} />
            <Route path="/forgot-password" element={<div>Forgot password page</div>} />
            <Route path="/verify-email" element={<VerifyStateProbe />} />
            <Route path="/setup" element={<div>Setup</div>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    </I18nProvider>,
  );
}

describe('AuthPage (P1b.4 pass 2)', () => {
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

  it('renders Italian by default and places language switch inside the glass layer outside the card', async () => {
    const user = userEvent.setup();
    renderAuthPage(fetchMock, '/login');

    expect(await screen.findByRole('button', { name: 'Accedi' })).toBeInTheDocument();
    const switchGroup = screen.getByRole('radiogroup');
    expect(switchGroup.closest('.auth-glass-card')).toBeNull();

    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(await screen.findByRole('button', { name: 'Sign In' })).toBeInTheDocument();
  });

  it('shows validation messages when submitting empty login fields', async () => {
    const user = userEvent.setup();
    renderAuthPage(fetchMock, '/login');

    await user.click(await screen.findByRole('button', { name: 'Accedi' }));

    expect(await screen.findByText(/Inserisci il tuo indirizzo email/i)).toBeInTheDocument();
    expect(screen.getByText(/Inserisci la password/i)).toBeInTheDocument();
  });

  it('submits LoginRequest payload to /api/auth/login and navigates to /setup on 200', async () => {
    const user = userEvent.setup();
    renderAuthPage(fetchMock, '/login');

    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'rotated-csrf' });
      if (url === '/api/auth/me') {
        return jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401);
      }
      if (url === '/api/auth/providers') return jsonResponse({ providers: [] });
      if (url === '/api/auth/login') return jsonResponse(USER_FIXTURE, 200);
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    await user.type(await screen.findByLabelText(/Email/i), 'user@tailorai.local');
    await user.type(screen.getByLabelText(/Password/i), 'supersecret');
    await user.click(screen.getByRole('button', { name: 'Accedi' }));

    expect(await screen.findByText('Setup')).toBeInTheDocument();

    const loginCall = fetchMock.mock.calls.find(([url]) => url === '/api/auth/login');
    expect(loginCall?.[1]?.body).toBe(
      JSON.stringify({ email: 'user@tailorai.local', password: 'supersecret', rememberMe: false }),
    );
  });

  it('sends rememberMe: true when Keep me signed in checkbox is checked and links to /forgot-password (P1c.10a/10b)', async () => {
    const user = userEvent.setup();
    renderAuthPage(fetchMock, '/login');

    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'rotated-csrf' });
      if (url === '/api/auth/me') {
        return jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401);
      }
      if (url === '/api/auth/providers') return jsonResponse({ providers: [] });
      if (url === '/api/auth/login') return jsonResponse(USER_FIXTURE, 200);
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(screen.getByRole('link', { name: 'Forgot password?' })).toHaveAttribute(
      'href',
      '/forgot-password',
    );

    const rememberCheckbox = screen.getByRole('checkbox', {
      name: /Keep me signed in on this machine/i,
    });
    expect(rememberCheckbox).not.toBeChecked();
    await user.click(rememberCheckbox);
    expect(rememberCheckbox).toBeChecked();

    await user.type(screen.getByLabelText(/Email address/i), 'user@tailorai.local');
    await user.type(screen.getByLabelText(/Password/i), 'supersecret');
    await user.click(screen.getByRole('button', { name: 'Sign In' }));

    expect(await screen.findByText('Setup')).toBeInTheDocument();
    const loginCall = fetchMock.mock.calls.find(([url]) => url === '/api/auth/login');
    expect(loginCall?.[1]?.body).toBe(
      JSON.stringify({ email: 'user@tailorai.local', password: 'supersecret', rememberMe: true }),
    );
  });

  it('displays Wrong email or password banner and marks inputs invalid on 401', async () => {
    const user = userEvent.setup();
    renderAuthPage(fetchMock, '/login');

    await screen.findByLabelText(/Email/i);
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        { detail: { code: 'invalid_credentials', message: 'Invalid email or password' } },
        401,
      ),
    );

    await user.type(screen.getByLabelText(/Email/i), 'user@tailorai.local');
    await user.type(screen.getByLabelText(/Password/i), 'wrongpass');
    await user.click(screen.getByRole('button', { name: 'Accedi' }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Email o password non validi');
    expect(screen.getByLabelText(/Email/i)).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByLabelText(/Password/i)).toHaveAttribute('aria-invalid', 'true');
  });

  it('shows amber Email not verified yet banner on 403 email_not_verified and calls resend-code on Enter code', async () => {
    const user = userEvent.setup();
    renderAuthPage(fetchMock, '/login');

    await screen.findByLabelText(/Email/i);
    fetchMock
      .mockResolvedValueOnce(
        jsonResponse(
          { detail: { code: 'email_not_verified', message: 'Verify email first' } },
          403,
        ),
      )
      .mockResolvedValueOnce(new Response(null, { status: 204 }));

    await user.type(screen.getByLabelText(/Email/i), 'user@tailorai.local');
    await user.type(screen.getByLabelText(/Password/i), 'ValidPass1!');
    await user.click(screen.getByRole('button', { name: 'Accedi' }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Email non ancora verificata');
    await user.click(screen.getByRole('button', { name: 'Inserisci codice' }));

    expect(await screen.findByText('Verify email screen')).toBeInTheDocument();
    expect(screen.getByTestId('verify-state-sent')).toHaveTextContent('yes');
    const resendCall = fetchMock.mock.calls.find(([url]) => url === '/api/auth/resend-code');
    expect(resendCall?.[1]?.body).toBe(JSON.stringify({ email: 'user@tailorai.local' }));
  });

  it('handles OAuth redirect with valid provider, missing provider, and hostile provider, removing query from URL', async () => {
    const user = userEvent.setup();
    const first = renderAuthPage(
      fetchMock,
      '/login?error=oauth_email_unverified&provider=google',
      ['github', 'google'],
    );
    await user.click(screen.getByRole('radio', { name: 'EN' }));

    const alertGoogle = await screen.findByRole('alert');
    expect(alertGoogle).toHaveTextContent('Google could not confirm your email');
    await waitFor(() => {
      expect(screen.getByTestId('location-probe')).toHaveTextContent('/login');
      expect(screen.getByTestId('location-probe').textContent).not.toContain('error=');
    });
    first.unmount();

    const second = renderAuthPage(fetchMock, '/login?error=oauth_failed', ['github']);
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    const alertMissing = await screen.findByRole('alert');
    expect(alertMissing).toHaveTextContent('Sign-in did not complete');
    expect(alertMissing).not.toHaveTextContent('Google');
    expect(alertMissing).not.toHaveTextContent('GitHub');
    await waitFor(() => {
      expect(screen.getByTestId('location-probe')).toHaveTextContent('/login');
    });
    second.unmount();

    renderAuthPage(
      fetchMock,
      '/login?error=oauth_failed&provider=%3Cscript%3Ealert(1)%3C%2Fscript%3E',
      ['github'],
    );
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    const alertHostile = await screen.findByRole('alert');
    expect(alertHostile).toHaveTextContent('Sign-in did not complete');
    expect(alertHostile.textContent).not.toContain('script');
    expect(alertHostile.textContent).not.toContain('alert');
    await waitFor(() => {
      expect(screen.getByTestId('location-probe')).toHaveTextContent('/login');
    });
  });

  it('tracks password policy hints live and enforces Zod policy before submit', async () => {
    const user = userEvent.setup();
    renderAuthPage(fetchMock, '/signup');

    const lengthHint = await screen.findByText('Almeno 8 caratteri');
    const upperHint = screen.getByText('Una lettera maiuscola');
    const specialHint = screen.getByText('Un carattere speciale (es. ! ? # $)');

    expect(lengthHint.closest('[data-met]')).toHaveAttribute('data-met', 'false');
    expect(upperHint.closest('[data-met]')).toHaveAttribute('data-met', 'false');
    expect(specialHint.closest('[data-met]')).toHaveAttribute('data-met', 'false');

    const passwordInput = screen.getByLabelText(/Password/i);
    await user.type(passwordInput, 'longenough');
    expect(lengthHint.closest('[data-met]')).toHaveAttribute('data-met', 'true');
    expect(upperHint.closest('[data-met]')).toHaveAttribute('data-met', 'false');

    await user.type(passwordInput, 'A');
    expect(upperHint.closest('[data-met]')).toHaveAttribute('data-met', 'true');
    expect(specialHint.closest('[data-met]')).toHaveAttribute('data-met', 'false');

    await user.type(screen.getByLabelText(/Email/i), 'user@tailorai.local');
    await user.click(screen.getByRole('button', { name: 'Crea account' }));
    expect(fetchMock.mock.calls.some(([u]) => u === '/api/auth/signup')).toBe(false);

    await user.type(passwordInput, '!');
    expect(specialHint.closest('[data-met]')).toHaveAttribute('data-met', 'true');
  });

  it('submits signup and navigates to /verify-email with codeSentAt on 202 without creating a session', async () => {
    const user = userEvent.setup();
    renderAuthPage(fetchMock, '/signup');

    await screen.findByLabelText(/Email/i);
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ email: 'user@tailorai.local', verificationRequired: true }, 202),
    );

    await user.type(screen.getByLabelText(/Email/i), 'user@tailorai.local');
    await user.type(screen.getByLabelText(/Password/i), 'StrongPass1!');
    await user.click(screen.getByRole('button', { name: 'Crea account' }));

    expect(await screen.findByText('Verify email screen')).toBeInTheDocument();
    expect(screen.getByTestId('verify-state-email')).toHaveTextContent('user@tailorai.local');
    expect(screen.getByTestId('verify-state-sent')).toHaveTextContent('yes');
    expect(localStorage.length).toBe(0);
    expect(document.body.textContent).not.toMatch(/\b(Suite|Fit)\b/);
  });

  it('shows server 422 message on password field and Too many attempts on 429', async () => {
    const user = userEvent.setup();
    renderAuthPage(fetchMock, '/signup');

    await screen.findByLabelText(/Email/i);
    fetchMock
      .mockResolvedValueOnce(
        jsonResponse({ detail: [{ loc: ['body', 'password'], msg: 'Server weak password' }] }, 422),
      )
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'too_many_attempts', message: 'Rate limited' } }, 429, {
          'Retry-After': '120',
        }),
      );

    await user.type(screen.getByLabelText(/Email/i), 'user@tailorai.local');
    await user.type(screen.getByLabelText(/Password/i), 'StrongPass1!');
    await user.click(screen.getByRole('button', { name: 'Crea account' }));

    expect(await screen.findByText('Server weak password')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Crea account' }));
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Troppi tentativi');
    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Crea account' })).toBeDisabled();
    });
  });

  it('redirects back to the requested protected route after login and falls back to /setup when state is missing or unsafe (P2.9)', async () => {
    const user = userEvent.setup();
    let authenticated = false;

    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'redirect-csrf' });
      if (url === '/api/auth/me') {
        return authenticated
          ? jsonResponse(USER_FIXTURE, 200)
          : jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401);
      }
      if (url === '/api/auth/providers') return jsonResponse({ providers: [] });
      if (url === '/api/auth/login') {
        authenticated = true;
        return jsonResponse(USER_FIXTURE, 200);
      }
      return jsonResponse({ detail: { code: 'not_found', message: `Unmocked ${url}` } }, 404);
    });

    const first = render(
      <I18nProvider>
        <MemoryRouter initialEntries={['/quantization?tab=history#top']}>
          <AuthProvider>
            <LocationProbe />
            <Routes>
              <Route path="/login" element={<AuthPage initialMode="login" />} />
              <Route element={<RequireAuth />}>
                <Route path="/setup" element={<div>Setup</div>} />
                <Route path="/quantization" element={<div>Quantization target</div>} />
              </Route>
            </Routes>
          </AuthProvider>
        </MemoryRouter>
      </I18nProvider>,
    );

    await user.type(await screen.findByLabelText(/Email/i), 'user@tailorai.local');
    await user.type(screen.getByLabelText(/Password/i), 'supersecret');
    await user.click(screen.getByRole('button', { name: 'Accedi' }));

    expect(await screen.findByText('Quantization target')).toBeInTheDocument();
    expect(screen.getByTestId('location-probe')).toHaveTextContent('/quantization?tab=history');
    first.unmount();

    // Unsafe external target in state.from falls back to /setup.
    authenticated = false;
    render(
      <I18nProvider>
        <MemoryRouter
          initialEntries={[{ pathname: '/login', state: { from: { pathname: '//evil.example/phish' } } }]}
        >
          <AuthProvider>
            <LocationProbe />
            <Routes>
              <Route path="/login" element={<AuthPage initialMode="login" />} />
              <Route path="/setup" element={<div>Setup</div>} />
            </Routes>
          </AuthProvider>
        </MemoryRouter>
      </I18nProvider>,
    );

    await user.type(await screen.findByLabelText(/Email/i), 'user@tailorai.local');
    await user.type(screen.getByLabelText(/Password/i), 'supersecret');
    await user.click(screen.getByRole('button', { name: 'Accedi' }));

    expect(await screen.findByText('Setup')).toBeInTheDocument();
    expect(screen.getByTestId('location-probe')).toHaveTextContent('/setup');
  });
});
