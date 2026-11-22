import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '@/features/auth/AuthContext';
import { VerifyEmailPage } from '@/features/auth/components/VerifyEmailPage';
import { clearCsrfToken } from '@/lib/http';
import { I18nProvider } from '@/lib/i18n';

const USER_FIXTURE = {
  id: '11111111-1111-4111-8111-111111111111',
  email: 'alvise@tailorai.dev',
  createdAt: '2026-11-22T12:00:00Z',
  updatedAt: '2026-11-22T12:00:00Z',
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

function renderVerifyPage(
  fetchMock: ReturnType<typeof vi.fn<typeof fetch>>,
  state: { email: string; codeSentAt?: number } = {
    email: 'alvise@tailorai.dev',
    codeSentAt: Date.now(),
  },
) {
  fetchMock
    .mockResolvedValueOnce(jsonResponse({ csrfToken: 'startup-csrf' }))
    .mockResolvedValueOnce(
      jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401),
    );

  return render(
    <I18nProvider>
      <MemoryRouter initialEntries={[{ pathname: '/verify-email', state }]}>
        <AuthProvider>
          <Routes>
            <Route path="/verify-email" element={<VerifyEmailPage />} />
            <Route path="/signup" element={<div>Signup page</div>} />
            <Route path="/setup" element={<div>Setup page</div>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    </I18nProvider>,
  );
}

describe('VerifyEmailPage (P1b.4 pass 2)', () => {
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

  it('defaults to Italian, switches live to English, and supports typing, backspace and paste', async () => {
    const user = userEvent.setup();
    renderVerifyPage(fetchMock);

    const boxes = await Promise.all(
      [1, 2, 3, 4, 5, 6].map((n) => screen.findByLabelText(`Cifra ${n} di 6`)),
    );

    expect(boxes[0]).toHaveAttribute('inputmode', 'numeric');
    expect(boxes[0]).toHaveAttribute('autocomplete', 'one-time-code');

    await user.click(boxes[0]!);
    await user.keyboard('482');
    expect(boxes[0]).toHaveValue('4');
    expect(boxes[1]).toHaveValue('8');
    expect(boxes[2]).toHaveValue('2');
    expect(boxes[3]).toHaveFocus();

    await user.keyboard('{Backspace}');
    expect(boxes[2]).toHaveValue('');
    expect(boxes[2]).toHaveFocus();

    await user.click(boxes[0]!);
    await user.paste('482190');
    expect(boxes.map((b) => (b as HTMLInputElement).value)).toEqual(['4', '8', '2', '1', '9', '0']);

    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(await screen.findByLabelText('Digit 1 of 6')).toBeInTheDocument();
  });

  it('submits email + 6-digit code to POST /api/auth/verify-email and navigates to /setup on 200', async () => {
    const user = userEvent.setup();
    renderVerifyPage(fetchMock);

    fetchMock
      .mockResolvedValueOnce(jsonResponse(USER_FIXTURE, 200))
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'rotated-csrf' }, 200));

    const box1 = await screen.findByLabelText('Cifra 1 di 6');
    await user.click(box1);
    await user.paste('482190');
    await user.click(screen.getByRole('button', { name: 'Verifica e continua' }));

    expect(await screen.findByText('Setup page')).toBeInTheDocument();

    const verifyCall = fetchMock.mock.calls.find(([url]) => url === '/api/auth/verify-email');
    expect(verifyCall?.[1]?.body).toBe(
      JSON.stringify({ email: 'alvise@tailorai.dev', code: '482190' }),
    );
  });

  it('shows attemptsRemaining text for 4, 1 and 0 and disables boxes until Retry-After passes on 429', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    renderVerifyPage(fetchMock);

    await user.click(screen.getByRole('radio', { name: 'EN' }));

    fetchMock
      .mockResolvedValueOnce(
        jsonResponse(
          { detail: { code: 'invalid_code', message: 'Wrong', attemptsRemaining: 4 } },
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
        jsonResponse(
          { detail: { code: 'invalid_code', message: 'Wrong', attemptsRemaining: 0 } },
          422,
        ),
      )
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'too_many_attempts', message: 'Blocked' } }, 429, {
          'Retry-After': '15',
        }),
      );

    const box1 = await screen.findByLabelText('Digit 1 of 6');
    await user.click(box1);
    await user.paste('111111');
    const submitBtn = screen.getByRole('button', { name: 'Verify and continue' });

    await user.click(submitBtn);
    expect(await screen.findByText('Wrong code. 4 attempts left.')).toBeInTheDocument();
    expect(box1).toHaveAttribute('aria-invalid', 'true');

    await user.click(submitBtn);
    expect(await screen.findByText('Wrong code. 1 attempt left.')).toBeInTheDocument();

    await user.click(submitBtn);
    expect(await screen.findByText('Wrong code. 0 attempts left.')).toBeInTheDocument();

    await user.click(submitBtn);
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Too many wrong codes');
    expect(alert).toHaveTextContent('Retry available in 15s');

    for (let i = 1; i <= 6; i += 1) {
      expect(screen.getByLabelText(`Digit ${i} of 6`)).toBeDisabled();
    }
    expect(submitBtn).toBeDisabled();

    act(() => {
      vi.advanceTimersByTime(15_000);
    });

    await waitFor(() => {
      expect(screen.getByLabelText('Digit 1 of 6')).toBeEnabled();
    });
    expect(submitBtn).toBeEnabled();
  });

  it('shows expired banner after 10 minutes when send time is known and resets on resend', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    renderVerifyPage(fetchMock, { email: 'alvise@tailorai.dev', codeSentAt: Date.now() });

    await user.click(screen.getByRole('radio', { name: 'EN' }));
    await screen.findByLabelText('Digit 1 of 6');

    act(() => {
      vi.advanceTimersByTime(10 * 60 * 1000);
    });

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('This code has expired');
    const sendNewBtn = screen.getByRole('button', { name: 'Send a new code' });
    expect(sendNewBtn).toBeInTheDocument();

    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));
    await user.click(sendNewBtn);

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/auth/resend-code',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ email: 'alvise@tailorai.dev' }),
        }),
      );
    });
    expect(screen.queryByText('This code has expired')).not.toBeInTheDocument();
  });

  it('shows only generic wrong-or-expired text when send time is unknown (reload) and never claims expired from server', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    renderVerifyPage(fetchMock, { email: 'alvise@tailorai.dev' });

    await user.click(screen.getByRole('radio', { name: 'EN' }));
    const box1 = await screen.findByLabelText('Digit 1 of 6');

    act(() => {
      vi.advanceTimersByTime(11 * 60 * 1000);
    });
    expect(screen.queryByText('This code has expired')).not.toBeInTheDocument();

    fetchMock.mockResolvedValueOnce(
      jsonResponse({ detail: { code: 'invalid_code', message: 'Code expired' } }, 422),
    );

    await user.click(box1);
    await user.paste('111111');
    await user.click(screen.getByRole('button', { name: 'Verify and continue' }));

    expect(
      await screen.findByText('Wrong or expired code. Check the digits or request a new code.'),
    ).toBeInTheDocument();
    expect(screen.queryByText('This code has expired')).not.toBeInTheDocument();
  });
});
