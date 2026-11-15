import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '@/features/auth/AuthContext';
import { SecurityPage } from '@/features/security/components/SecurityPage';
import { clearCsrfToken, refreshCsrfToken } from '@/lib/suite-http';

const ENGINEER_USER = {
  id: '22222222-2222-4222-8222-222222222222',
  email: 'eng@quantlab.io',
  role: 'software_engineer',
  groups: [],
  permissions: [],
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

describe('SecurityPage', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(async () => {
    clearCsrfToken();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
    fetchMock.mockResolvedValueOnce(jsonResponse({ csrfToken: 'suite-csrf' }));
    await refreshCsrfToken();
    fetchMock.mockReset();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('shows policy and completes 2FA TOTP setup and verification', async () => {
    const user = userEvent.setup();

    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      const method = (init?.method ?? 'GET').toUpperCase();

      if (url === '/api/suite/auth/me' && method === 'GET') {
        return jsonResponse(ENGINEER_USER);
      }
      if (url === '/api/suite/auth/2fa/status' && method === 'GET') {
        return jsonResponse({ enabled: false, required: false, airGapped: false });
      }
      if (url === '/api/suite/auth/security/policy' && method === 'GET') {
        return jsonResponse({
          airGapped: false,
          requireAdmin2fa: true,
          githubOauthEnabled: true,
          ssoEnabled: true,
        });
      }
      if (url === '/api/suite/auth/2fa/setup' && method === 'POST') {
        return jsonResponse({
          secret: 'JBSWY3DPEHPK3PXP',
          otpauthUri: 'otpauth://totp/TailorAI%20Suite:eng@quantlab.io?secret=JBSWY3DPEHPK3PXP',
        });
      }
      if (url === '/api/suite/auth/2fa/verify' && method === 'POST') {
        return jsonResponse({ enabled: true, required: false, airGapped: false });
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    render(
      <MemoryRouter>
        <AuthProvider>
          <SecurityPage />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText('Non attivo')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Configura 2FA' }));
    expect(await screen.findByText('JBSWY3DPEHPK3PXP')).toBeInTheDocument();

    await user.type(screen.getByLabelText('Codice a 6 cifre'), '123456');
    await user.click(screen.getByRole('button', { name: 'Verifica e attiva' }));

    expect(
      await screen.findByText('Autenticazione a due fattori (2FA TOTP) attivata.'),
    ).toBeInTheDocument();
  });
});
