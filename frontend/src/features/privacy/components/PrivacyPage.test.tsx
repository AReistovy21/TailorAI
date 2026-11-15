import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '@/features/auth/AuthContext';
import { PrivacyPage } from '@/features/privacy/components/PrivacyPage';
import { clearCsrfToken, refreshCsrfToken } from '@/lib/suite-http';

const ADMIN_USER = {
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

describe('PrivacyPage', () => {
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

  it('exports user data and purges expired auth logs', async () => {
    const user = userEvent.setup();

    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      const method = (init?.method ?? 'GET').toUpperCase();

      if (url === '/api/suite/auth/me' && method === 'GET') {
        return jsonResponse(ADMIN_USER);
      }
      if (url.startsWith('/api/suite/privacy/auth-logs?') && method === 'GET') {
        return jsonResponse({
          items: [
            {
              id: 'dddddddd-dddd-4ddd-8ddd-dddddddddddd',
              userId: ADMIN_USER.id,
              email: ADMIN_USER.email,
              event: 'login_success',
              ipAddress: '127.0.0.1',
              createdAt: '2026-11-15T12:00:00Z',
            },
          ],
          total: 1,
          retentionDays: 90,
        });
      }
      if (url === '/api/suite/privacy/me/export' && method === 'GET') {
        return jsonResponse({
          exportedAt: '2026-11-15T12:30:00Z',
          account: ADMIN_USER,
          apiKeys: [],
          authLogs: [],
        });
      }
      if (url === '/api/suite/privacy/auth-logs/purge' && method === 'POST') {
        return jsonResponse({ deletedCount: 3, retentionDays: 90 });
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    render(
      <MemoryRouter>
        <AuthProvider>
          <PrivacyPage />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText('login_success')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Esporta i miei dati' }));
    expect(await screen.findByText('Esportazione completata.')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Esegui pulizia log scaduti' }));
    expect(
      await screen.findByText(
        'Pulizia completata: 3 log scaduti eliminati (conservazione 90 giorni).',
      ),
    ).toBeInTheDocument();
  });
});
