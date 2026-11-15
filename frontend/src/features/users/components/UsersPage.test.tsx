import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '@/features/auth/AuthContext';
import { UsersPage } from '@/features/users/components/UsersPage';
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

const ENGINEER_USER = {
  id: '22222222-2222-4222-8222-222222222222',
  email: 'eng@quantlab.io',
  role: 'software_engineer',
  groups: ['llm_team'],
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

describe('UsersPage', () => {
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

  it('lists users, creates a new user, and toggles active status', async () => {
    const user = userEvent.setup();

    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      const method = (init?.method ?? 'GET').toUpperCase();

      if (url === '/api/suite/auth/me') {
        return jsonResponse(ADMIN_USER, 200);
      }
      if (url.startsWith('/api/suite/users?') && method === 'GET') {
        return jsonResponse({ items: [ADMIN_USER, ENGINEER_USER], total: 2 }, 200);
      }
      if (url === '/api/suite/users' && method === 'POST') {
        return jsonResponse(
          {
            ...ENGINEER_USER,
            id: '33333333-3333-4333-8333-333333333333',
            email: 'nuovo@quantlab.io',
          },
          201,
        );
      }
      if (url === `/api/suite/users/${ENGINEER_USER.id}` && method === 'PATCH') {
        return jsonResponse({ ...ENGINEER_USER, isActive: false }, 200);
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    render(
      <MemoryRouter>
        <AuthProvider>
          <UsersPage />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText('eng@quantlab.io')).toBeInTheDocument();

    await user.type(screen.getByLabelText('Email'), 'nuovo@quantlab.io');
    await user.type(screen.getByLabelText('Password iniziale'), 'password-sicura-1');
    await user.type(screen.getByLabelText('Gruppi (separati da virgola)'), 'llm_team');
    await user.click(screen.getByRole('button', { name: 'Crea utente' }));

    expect(await screen.findByText('nuovo@quantlab.io')).toBeInTheDocument();

    const deactivateButtons = screen.getAllByRole('button', { name: 'Disattiva' });
    await user.click(deactivateButtons[2]!);

    expect(await screen.findByText('Disattivato')).toBeInTheDocument();
  });
});
