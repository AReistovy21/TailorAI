import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '@/features/auth/AuthContext';
import { ApiKeysPage } from '@/features/api-keys/components/ApiKeysPage';
import { clearCsrfToken, refreshCsrfToken } from '@/lib/suite-http';

const ADMIN_USER = {
  id: '11111111-1111-4111-8111-111111111111',
  email: 'admin@quantlab.io',
  role: 'admin',
  groups: [],
  permissions: ['users:manage', 'groups:manage'],
  isActive: true,
  createdAt: '2026-11-15T12:00:00Z',
  updatedAt: '2026-11-15T12:00:00Z',
};

const CREATED_KEY = {
  id: 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
  name: 'CI Pipeline',
  keyPrefix: 'tai_secret12',
  expiresAt: null,
  revokedAt: null,
  lastUsedAt: null,
  createdAt: '2026-11-15T12:00:00Z',
  rawKey: 'tai_secret1234567890abcdef',
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('ApiKeysPage', () => {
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

  it('lists, creates, shows one-time secret, and revokes an API key', async () => {
    const user = userEvent.setup();

    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      const method = (init?.method ?? 'GET').toUpperCase();

      if (url === '/api/suite/auth/me' && method === 'GET') {
        return jsonResponse(ADMIN_USER);
      }
      if (url.startsWith('/api/suite/api-keys?') && method === 'GET') {
        return jsonResponse({ items: [], total: 0 });
      }
      if (url === '/api/suite/api-keys' && method === 'POST') {
        return jsonResponse(CREATED_KEY, 201);
      }
      if (url === `/api/suite/api-keys/${CREATED_KEY.id}` && method === 'DELETE') {
        return new Response(null, { status: 204 });
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    render(
      <MemoryRouter>
        <AuthProvider>
          <ApiKeysPage />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText('Nessuna API key generata.')).toBeInTheDocument();

    await user.type(screen.getByLabelText('Nome chiave'), 'CI Pipeline');
    await user.click(screen.getByRole('button', { name: 'Genera API Key' }));

    expect(await screen.findByText(CREATED_KEY.rawKey)).toBeInTheDocument();
    expect(screen.getByText('CI Pipeline')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Revoca' }));
    expect(await screen.findByText('Revocata')).toBeInTheDocument();
  });
});
