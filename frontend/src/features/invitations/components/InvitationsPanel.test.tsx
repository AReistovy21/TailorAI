import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { InvitationsPanel } from '@/features/invitations/components/InvitationsPanel';
import { clearCsrfToken, refreshCsrfToken } from '@/lib/suite-http';

const INVITE_FIXTURE = {
  id: '55555555-5555-4555-8555-555555555555',
  email: 'nuovo@quantlab.io',
  role: 'software_engineer',
  groups: [],
  status: 'pending' as const,
  expiresAt: '2026-11-18T12:00:00Z',
  createdAt: '2026-11-15T12:00:00Z',
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('InvitationsPanel', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(async () => {
    clearCsrfToken();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
    fetchMock.mockResolvedValueOnce(jsonResponse({ csrfToken: 'admin-csrf' }));
    await refreshCsrfToken();
    fetchMock.mockReset();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('creates an invitation, copies link, and revokes it', async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText },
      configurable: true,
    });

    fetchMock
      .mockResolvedValueOnce(jsonResponse({ items: [], total: 0 }, 200))
      .mockResolvedValueOnce(
        jsonResponse(
          {
            ...INVITE_FIXTURE,
            inviteUrl: 'http://localhost:5173/invite?token=abc123',
            emailSent: false,
          },
          201,
        ),
      )
      .mockResolvedValueOnce(
        jsonResponse({ ...INVITE_FIXTURE, status: 'revoked' }, 200),
      );

    render(<InvitationsPanel />);

    await user.type(await screen.findByLabelText('Email collega'), 'nuovo@quantlab.io');
    await user.click(screen.getByRole('button', { name: 'Invia invito' }));

    expect(await screen.findByText('Invito pronto per nuovo@quantlab.io')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Copia link di invito' }));
    expect(writeText).toHaveBeenCalledWith('http://localhost:5173/invite?token=abc123');
    expect(await screen.findByText('Link copiato')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Revoca' }));
    expect(await screen.findByText('Revocato')).toBeInTheDocument();
  });
});
