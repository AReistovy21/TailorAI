import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '@/features/auth/AuthContext';
import { GroupsPage } from '@/features/groups/components/GroupsPage';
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

const SYSTEM_GROUP = {
  id: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
  name: 'benchmarks',
  description: 'Access to benchmark suites and results',
  isSystem: true,
  memberCount: 0,
  createdAt: '2026-11-15T12:00:00Z',
  updatedAt: '2026-11-15T12:00:00Z',
};

const CUSTOM_GROUP = {
  id: 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
  name: 'research_team',
  description: 'Research squad',
  isSystem: false,
  memberCount: 0,
  createdAt: '2026-11-15T12:00:00Z',
  updatedAt: '2026-11-15T12:00:00Z',
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('GroupsPage', () => {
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

  it('lists system and custom groups, creates a custom group, and protects system groups', async () => {
    const user = userEvent.setup();

    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      const method = (init?.method ?? 'GET').toUpperCase();

      if (url === '/api/suite/auth/me' && method === 'GET') {
        return jsonResponse(ADMIN_USER);
      }
      if (url.startsWith('/api/suite/groups?') && method === 'GET') {
        return jsonResponse({ items: [SYSTEM_GROUP], total: 1 });
      }
      if (url.startsWith('/api/suite/users?') && method === 'GET') {
        return jsonResponse({ items: [ADMIN_USER, ENGINEER_USER], total: 2 });
      }
      if (url === '/api/suite/groups' && method === 'POST') {
        const parsed = JSON.parse(String(init?.body ?? '{}')) as {
          name: string;
          description: string | null;
        };
        expect(parsed).toEqual({
          name: 'research_team',
          description: 'Research squad',
        });
        return jsonResponse({ ...CUSTOM_GROUP, members: [] }, 201);
      }
      if (url === `/api/suite/groups/${SYSTEM_GROUP.id}` && method === 'GET') {
        return jsonResponse({ ...SYSTEM_GROUP, members: [] });
      }
      if (url === `/api/suite/groups/${CUSTOM_GROUP.id}` && method === 'GET') {
        return jsonResponse({ ...CUSTOM_GROUP, members: [] });
      }
      if (url === `/api/suite/groups/${CUSTOM_GROUP.id}/members` && method === 'POST') {
        return jsonResponse({
          ...CUSTOM_GROUP,
          memberCount: 1,
          members: [
            {
              id: ENGINEER_USER.id,
              email: ENGINEER_USER.email,
              role: ENGINEER_USER.role,
              isActive: ENGINEER_USER.isActive,
            },
          ],
        });
      }
      if (url === `/api/suite/groups/${CUSTOM_GROUP.id}` && method === 'DELETE') {
        return new Response(null, { status: 204 });
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    render(
      <MemoryRouter>
        <AuthProvider>
          <GroupsPage />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText('benchmarks')).toBeInTheDocument();

    // Validation check on invalid group name
    await user.type(screen.getByLabelText('Nome gruppo'), 'Invalid Name');
    await user.click(screen.getByRole('button', { name: 'Crea gruppo' }));
    expect(
      await screen.findByText(
        'Usa solo lettere minuscole, numeri e underscore (inizia con una lettera).',
      ),
    ).toBeInTheDocument();

    // Create custom group
    await user.clear(screen.getByLabelText('Nome gruppo'));
    await user.type(screen.getByLabelText('Nome gruppo'), 'research_team');
    await user.type(screen.getByLabelText('Descrizione (opzionale)'), 'Research squad');
    await user.click(screen.getByRole('button', { name: 'Crea gruppo' }));

    expect(
      await screen.findByRole('region', { name: 'Dettagli gruppo research_team' }),
    ).toBeInTheDocument();

    // Add member to custom group
    await user.selectOptions(screen.getByLabelText('Aggiungi utente'), ENGINEER_USER.id);
    await user.click(screen.getByRole('button', { name: 'Aggiungi membro' }));
    expect(await screen.findByText(ENGINEER_USER.email)).toBeInTheDocument();

    // Select system group and verify name is disabled and delete button is absent
    await user.click(screen.getByRole('button', { name: /benchmarks/i }));
    expect(
      await screen.findByRole('region', { name: 'Dettagli gruppo benchmarks' }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText('Nome gruppo', { selector: '#edit-group-name' })).toBeDisabled();
    expect(screen.queryByRole('button', { name: 'Elimina gruppo' })).not.toBeInTheDocument();
  });
});
