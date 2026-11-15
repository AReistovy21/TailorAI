import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AcceptInvitePage } from '@/features/invitations/components/AcceptInvitePage';
import { clearCsrfToken, refreshCsrfToken } from '@/lib/suite-http';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function LoginStub() {
  const location = useLocation();
  const state = location.state as { notice?: string } | null;
  return <div>Login: {state?.notice ?? 'nessun messaggio'}</div>;
}

describe('AcceptInvitePage', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(async () => {
    clearCsrfToken();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
    fetchMock.mockResolvedValueOnce(jsonResponse({ csrfToken: 'invite-csrf' }));
    await refreshCsrfToken();
    fetchMock.mockReset();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('verifies token, sets password, and redirects to /login with success notice', async () => {
    const user = userEvent.setup();
    fetchMock
      .mockResolvedValueOnce(
        jsonResponse({
          email: 'collega@quantlab.io',
          role: 'software_engineer',
          expiresAt: '2026-11-18T12:00:00Z',
        }),
      )
      .mockResolvedValueOnce(jsonResponse({ email: 'collega@quantlab.io' }, 200));

    render(
      <MemoryRouter initialEntries={['/invite?token=valid-token-1234567890']}>
        <Routes>
          <Route path="/invite" element={<AcceptInvitePage />} />
          <Route path="/login" element={<LoginStub />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText('collega@quantlab.io')).toBeInTheDocument();

    await user.type(screen.getByLabelText('Nuova password'), 'password-sicura-1');
    await user.type(screen.getByLabelText('Conferma password'), 'password-sicura-1');
    await user.click(screen.getByRole('button', { name: 'Attiva account' }));

    expect(
      await screen.findByText(
        'Login: Account attivato! Ora puoi accedere con la tua password.',
      ),
    ).toBeInTheDocument();
  });

  it('shows blocking error when token is expired (410)', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ detail: { code: 'invitation_expired', message: 'Expired' } }, 410),
    );

    render(
      <MemoryRouter initialEntries={['/invite?token=expired-token-123456']}>
        <Routes>
          <Route path="/invite" element={<AcceptInvitePage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByRole('alert')).toHaveTextContent('Questo invito è scaduto.');
  });
});
