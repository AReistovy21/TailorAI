import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { FitAuthProvider } from '@/features/fit-auth/FitAuthContext';
import { FitAuthPage } from '@/features/fit-auth/components/FitAuthPage';
import { clearFitCsrfToken } from '@/lib/fit-http';

const FIT_USER = {
  id: '44444444-4444-4444-8444-444444444444',
  email: 'trader@fit.io',
  createdAt: '2026-11-15T12:00:00Z',
  updatedAt: '2026-11-15T12:00:00Z',
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('FitAuthPage', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearFitCsrfToken();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('registers a new Fit user via open sign-up and navigates to /fit', async () => {
    const user = userEvent.setup();
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'fit-csrf-1' }))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401),
      )
      .mockResolvedValueOnce(jsonResponse(FIT_USER, 201))
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'fit-csrf-2' }));

    render(
      <MemoryRouter initialEntries={['/fit/signup']}>
        <FitAuthProvider>
          <Routes>
            <Route path="/fit/signup" element={<FitAuthPage initialMode="signup" />} />
            <Route path="/fit" element={<div>Area Tailor-Fit</div>} />
          </Routes>
        </FitAuthProvider>
      </MemoryRouter>,
    );

    await user.type(await screen.findByLabelText('Email'), 'trader@fit.io');
    await user.type(screen.getByLabelText('Password'), 'strong-password-1');
    await user.click(screen.getByRole('button', { name: 'Crea account' }));

    expect(await screen.findByText('Area Tailor-Fit')).toBeInTheDocument();
  });

  it('shows Italian error when email is already registered (409 email_taken)', async () => {
    const user = userEvent.setup();
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'fit-csrf-1' }))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401),
      )
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'email_taken', message: 'Already exists' } }, 409),
      );

    render(
      <MemoryRouter initialEntries={['/fit/signup']}>
        <FitAuthProvider>
          <Routes>
            <Route path="/fit/signup" element={<FitAuthPage initialMode="signup" />} />
          </Routes>
        </FitAuthProvider>
      </MemoryRouter>,
    );

    await user.type(await screen.findByLabelText('Email'), 'trader@fit.io');
    await user.type(screen.getByLabelText('Password'), 'strong-password-1');
    await user.click(screen.getByRole('button', { name: 'Crea account' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Esiste già un account Tailor-Fit con questa email.',
    );
  });
});
