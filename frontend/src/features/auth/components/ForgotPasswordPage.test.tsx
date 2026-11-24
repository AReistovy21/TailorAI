import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '@/features/auth/AuthContext';
import { AuthPage } from '@/features/auth/components/AuthPage';
import { ForgotPasswordPage } from '@/features/auth/components/ForgotPasswordPage';
import { clearCsrfToken } from '@/lib/http';
import { I18nProvider } from '@/lib/i18n';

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

function LoginWithProbe() {
  const location = useLocation();
  return (
    <div>
      <div data-testid="location-probe">{location.pathname}</div>
      <AuthPage initialMode="login" />
    </div>
  );
}

function renderForgotPassword(fetchMock: ReturnType<typeof vi.fn<typeof fetch>>) {
  fetchMock.mockImplementation(async (input) => {
    const url = typeof input === 'string' ? input : input.toString();
    if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'startup-csrf' });
    if (url === '/api/auth/me') {
      return jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401);
    }
    if (url === '/api/auth/providers') return jsonResponse({ providers: [] });
    return jsonResponse({ detail: { code: 'not_found', message: `Unmocked ${url}` } }, 404);
  });

  return render(
    <I18nProvider>
      <MemoryRouter initialEntries={['/forgot-password']}>
        <AuthProvider>
          <Routes>
            <Route path="/forgot-password" element={<ForgotPasswordPage />} />
            <Route path="/login" element={<LoginWithProbe />} />
            <Route path="/setup" element={<div>Setup page</div>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    </I18nProvider>,
  );
}

describe('ForgotPasswordPage (P1c.10a)', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    localStorage.clear();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it('sends email to POST /api/auth/forgot-password, shows neutral message regardless of email, and resets password to /login with success notice (no sign-in)', async () => {
    const user = userEvent.setup();
    renderForgotPassword(fetchMock);

    await user.click(screen.getByRole('radio', { name: 'EN' }));

    const emailInput = await screen.findByLabelText(/Email address/i);
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));

    await user.type(emailInput, 'unknown@tailorai.dev');
    await user.click(screen.getByRole('button', { name: /Send reset code/i }));

    // Neutral message: does not reveal whether the account exists.
    expect(
      await screen.findByText(/If an account exists for/i),
    ).toBeInTheDocument();

    const forgotCall = fetchMock.mock.calls.find(([url]) => url === '/api/auth/forgot-password');
    expect(forgotCall?.[1]?.body).toBe(JSON.stringify({ email: 'unknown@tailorai.dev' }));

    // Reused 6-digit code boxes + password policy hints
    const box1 = screen.getByLabelText('Digit 1 of 6');
    expect(box1).toHaveAttribute('inputmode', 'numeric');
    expect(box1).toHaveAttribute('autocomplete', 'one-time-code');

    const lengthHint = screen.getByText('At least 8 characters');
    const upperHint = screen.getByText('One uppercase letter');
    const specialHint = screen.getByText('One special character (for example ! ? # $)');
    expect(lengthHint.closest('[data-met]')).toHaveAttribute('data-met', 'false');

    const newPasswordInput = screen.getByLabelText(/New password/i);
    await user.type(newPasswordInput, 'NewStrong1!');
    expect(lengthHint.closest('[data-met]')).toHaveAttribute('data-met', 'true');
    expect(upperHint.closest('[data-met]')).toHaveAttribute('data-met', 'true');
    expect(specialHint.closest('[data-met]')).toHaveAttribute('data-met', 'true');

    await user.click(box1);
    await user.paste('654321');

    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));
    await user.click(screen.getByRole('button', { name: /Reset password/i }));

    const resetCall = fetchMock.mock.calls.find(([url]) => url === '/api/auth/reset-password');
    expect(resetCall?.[1]?.body).toBe(
      JSON.stringify({
        email: 'unknown@tailorai.dev',
        code: '654321',
        newPassword: 'NewStrong1!',
      }),
    );

    // Navigates to /login with a success notice, no automatic sign-in.
    expect(await screen.findByTestId('location-probe')).toHaveTextContent('/login');
    expect(await screen.findByRole('alert')).toHaveTextContent(/password.*updated|password.*reset/i);
  });

  it('shows attemptsRemaining on 422 invalid_code and locks out until Retry-After on 429', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    renderForgotPassword(fetchMock);

    await user.click(screen.getByRole('radio', { name: 'EN' }));
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));

    await user.type(await screen.findByLabelText(/Email address/i), 'alvise@tailorai.dev');
    await user.click(screen.getByRole('button', { name: /Send reset code/i }));

    const box1 = await screen.findByLabelText('Digit 1 of 6');
    await user.click(box1);
    await user.paste('111111');
    await user.type(screen.getByLabelText(/New password/i), 'NewStrong1!');

    fetchMock
      .mockResolvedValueOnce(
        jsonResponse(
          { detail: { code: 'invalid_code', message: 'Wrong', attemptsRemaining: 2 } },
          422,
        ),
      )
      .mockResolvedValueOnce(
        jsonResponse(
          { detail: { code: 'invalid_code', message: 'Wrong', attemptsRemaining: 1 } },
          422,
        ),
      )
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'too_many_attempts', message: 'Blocked' } }, 429, {
          'Retry-After': '10',
        }),
      );

    const submitBtn = screen.getByRole('button', { name: /Reset password/i });
    await user.click(submitBtn);
    expect(await screen.findByText('Wrong code. 2 attempts left.')).toBeInTheDocument();
    expect(box1).toHaveAttribute('aria-invalid', 'true');

    await user.click(submitBtn);
    expect(await screen.findByText('Wrong code. 1 attempt left.')).toBeInTheDocument();

    await user.click(submitBtn);
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Too many wrong codes');
    expect(alert).toHaveTextContent('Retry available in 10s');
    expect(box1).toBeDisabled();
    expect(submitBtn).toBeDisabled();

    act(() => {
      vi.advanceTimersByTime(10_000);
    });

    await waitFor(() => {
      expect(box1).toBeEnabled();
    });
  });

  it('handles 422 validation errors on newPassword and 403 csrf error', async () => {
    const user = userEvent.setup();
    renderForgotPassword(fetchMock);

    await user.click(screen.getByRole('radio', { name: 'EN' }));
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));

    await user.type(await screen.findByLabelText(/Email address/i), 'alvise@tailorai.dev');
    await user.click(screen.getByRole('button', { name: /Send reset code/i }));

    await user.click(await screen.findByLabelText('Digit 1 of 6'));
    await user.paste('123456');
    await user.type(screen.getByLabelText(/New password/i), 'NewStrong1!');

    fetchMock
      .mockResolvedValueOnce(
        jsonResponse(
          { detail: [{ loc: ['body', 'newPassword'], msg: 'Password rejected by policy' }] },
          422,
        ),
      )
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'forbidden', message: 'Forbidden' } }, 403),
      );

    await user.click(screen.getByRole('button', { name: /Reset password/i }));
    expect(await screen.findByText('Password rejected by policy')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Reset password/i }));
    expect(await screen.findByRole('alert')).toBeInTheDocument();
  });
});
