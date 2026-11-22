import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '@/app/App';
import { clearCsrfToken } from '@/lib/http';

const USER_FIXTURE = {
  id: '11111111-1111-4111-8111-111111111111',
  email: 'user@tailorai.local',
  createdAt: '2026-11-18T12:00:00Z',
  updatedAt: '2026-11-18T12:00:00Z',
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('App routing (P1.0f)', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('redirects unauthenticated users from /setup to /login', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'startup-csrf' }))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401),
      );

    render(
      <MemoryRouter initialEntries={['/setup']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    expect(await screen.findByRole('heading', { name: 'Accedi' })).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/\b(Suite|Fit)\b/);
  });

  it('redirects unauthenticated users from /machines to /login', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'startup-csrf' }))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401),
      );

    render(
      <MemoryRouter initialEntries={['/machines']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    expect(await screen.findByRole('heading', { name: 'Accedi' })).toBeInTheDocument();
  });

  it('redirects unauthenticated users from /first-answer to /login', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ csrfToken: 'startup-csrf' }))
      .mockResolvedValueOnce(
        jsonResponse({ detail: { code: 'not_authenticated', message: 'Sign in first' } }, 401),
      );

    render(
      <MemoryRouter initialEntries={['/first-answer']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    expect(await screen.findByRole('heading', { name: 'Accedi' })).toBeInTheDocument();
  });

  it('renders /setup when authenticated, navigates to /machines and /first-answer, and logs out to /login', async () => {
    const user = userEvent.setup();
    const csrfResponses = [
      jsonResponse({ csrfToken: 'startup-csrf' }),
      jsonResponse({ csrfToken: 'anon-csrf' }),
    ];
    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') {
        return csrfResponses.shift() ?? jsonResponse({ csrfToken: 'anon-csrf' });
      }
      if (url === '/api/auth/me') {
        return jsonResponse(USER_FIXTURE, 200);
      }
      if (url === '/api/auth/logout') {
        return new Response(null, { status: 204 });
      }
      if (url.startsWith('/api/lab/')) {
        return jsonResponse({ items: [], total: 0 }, 200);
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    render(
      <MemoryRouter initialEntries={['/setup']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    expect(await screen.findByText('user@tailorai.local')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Setup' })).toBeInTheDocument();

    await user.click(screen.getByRole('link', { name: 'Vai a Prima risposta' }));
    expect(await screen.findByRole('heading', { name: 'Prima risposta' })).toBeInTheDocument();

    await user.click(screen.getByRole('link', { name: 'Macchine' }));
    expect(await screen.findByRole('heading', { name: 'Macchine' })).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/\b(Suite|Fit)\b/);

    await user.click(screen.getByRole('button', { name: 'Esci' }));
    expect(await screen.findByRole('heading', { name: 'Accedi' })).toBeInTheDocument();
  });
});
