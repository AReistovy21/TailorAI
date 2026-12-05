import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { clearCsrfToken } from '@/lib/http';
import { I18nProvider, LanguageSwitch } from '@/lib/i18n';
import { SettingsPage } from './SettingsPage';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function LocationProbe() {
  const location = useLocation();
  return <div data-testid="settings-location">{`${location.pathname}${location.search}`}</div>;
}

function renderSettingsPage(initialEntry = '/settings') {
  return render(
    <I18nProvider>
      <LanguageSwitch />
      <MemoryRouter initialEntries={[initialEntry]}>
        <LocationProbe />
        <Routes>
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/login" element={<div>Login page</div>} />
        </Routes>
      </MemoryRouter>
    </I18nProvider>,
  );
}

describe('SettingsPage (P1c.8b)', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    localStorage.clear();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('renders empty state in Italian and English, uses a password field, and saves a token without ever displaying it again', async () => {
    const user = userEvent.setup();
    const secretToken = 'hf_super_secret_token_123456';

    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'csrf-settings' });
      if (url === '/api/auth/hf-token' && (!init?.method || init.method === 'GET')) {
        return jsonResponse({ isSet: false }, 200);
      }
      if (url === '/api/auth/hf-token' && init?.method === 'PUT') {
        return jsonResponse({ isSet: true }, 200);
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderSettingsPage();

    expect(await screen.findByRole('heading', { name: 'Impostazioni' })).toBeInTheDocument();
    expect(screen.getByText('Non impostato')).toBeInTheDocument();

    const input = screen.getByLabelText('Token di accesso');
    expect(input).toHaveAttribute('type', 'password');

    const link = screen.getByRole('link', { name: /huggingface\.co\/settings\/tokens/i });
    expect(link).toHaveAttribute('href', 'https://huggingface.co/settings/tokens');

    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(screen.getByRole('heading', { name: 'Settings' })).toBeInTheDocument();
    expect(screen.getByText('Not set')).toBeInTheDocument();

    const enInput = screen.getByLabelText('Access token');
    await user.type(enInput, secretToken);
    await user.click(screen.getByRole('button', { name: 'Save' }));

    await waitFor(() => {
      expect(screen.getAllByText('Token saved').length).toBeGreaterThanOrEqual(2);
    });

    const putCall = fetchMock.mock.calls.find(
      ([url, init]) => url === '/api/auth/hf-token' && init?.method === 'PUT',
    );
    expect(putCall?.[1]?.body).toBe(JSON.stringify({ token: secretToken }));
    expect(new Headers(putCall?.[1]?.headers).get('X-CSRF-Token')).toBe('csrf-settings');

    // Token must never be shown in the DOM after saving.
    expect(document.body.textContent).not.toContain(secretToken);
    expect(screen.queryByLabelText('Access token')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Replace' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Remove' })).toBeInTheDocument();
  });

  it('validates non-empty non-whitespace token via Zod before sending PUT', async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/hf-token' && (!init?.method || init.method === 'GET')) {
        return jsonResponse({ isSet: false }, 200);
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderSettingsPage();
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    await screen.findByLabelText('Access token');

    await user.click(screen.getByRole('button', { name: 'Save' }));
    expect(screen.getByLabelText('Access token')).toHaveAttribute('aria-invalid', 'true');
    expect(
      fetchMock.mock.calls.some(([, init]) => init?.method === 'PUT'),
    ).toBe(false);

    await user.type(screen.getByLabelText('Access token'), 'hf_bad space');
    await user.click(screen.getByRole('button', { name: 'Save' }));
    expect(
      fetchMock.mock.calls.some(([, init]) => init?.method === 'PUT'),
    ).toBe(false);
  });

  it('supports Replace and Remove (DELETE /api/auth/hf-token 204) from the saved state', async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'csrf-saved' });
      if (url === '/api/auth/hf-token' && (!init?.method || init.method === 'GET')) {
        return jsonResponse({ isSet: true }, 200);
      }
      if (url === '/api/auth/hf-token' && init?.method === 'DELETE') {
        return new Response(null, { status: 204 });
      }
      if (url === '/api/auth/hf-token' && init?.method === 'PUT') {
        return jsonResponse({ isSet: true }, 200);
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderSettingsPage();
    await user.click(screen.getByRole('radio', { name: 'EN' }));

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Replace' })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: 'Replace' }));
    const replaceInput = screen.getByLabelText('Access token');
    expect(replaceInput).toHaveValue('');
    expect(replaceInput).toHaveAttribute('type', 'password');

    await user.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(screen.getByRole('button', { name: 'Remove' })).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Remove' }));

    await waitFor(() => {
      expect(screen.getByText('Not set')).toBeInTheDocument();
    });
    const deleteCall = fetchMock.mock.calls.find(
      ([url, init]) => url === '/api/auth/hf-token' && init?.method === 'DELETE',
    );
    expect(deleteCall).toBeDefined();
    expect(new Headers(deleteCall?.[1]?.headers).get('X-CSRF-Token')).toBe('csrf-saved');
  });

  it('renders Hub rejection banner on 422 invalid_hf_token and clear messages on 503 hf_token_unavailable and hub_unavailable', async () => {
    const user = userEvent.setup();
    let putCount = 0;

    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'csrf-err' });
      if (url === '/api/auth/hf-token' && (!init?.method || init.method === 'GET')) {
        return jsonResponse({ isSet: false }, 200);
      }
      if (url === '/api/auth/hf-token' && init?.method === 'PUT') {
        putCount += 1;
        if (putCount === 1) {
          return jsonResponse(
            { detail: { code: 'invalid_hf_token', message: 'Rejected by Hub' } },
            422,
          );
        }
        if (putCount === 2) {
          return jsonResponse(
            { detail: { code: 'hf_token_unavailable', message: 'No server key' } },
            503,
          );
        }
        return jsonResponse(
          { detail: { code: 'hub_unavailable', message: 'Hub unreachable' } },
          503,
        );
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderSettingsPage();
    await user.click(screen.getByRole('radio', { name: 'EN' }));

    const input = await screen.findByLabelText('Access token');
    await user.type(input, 'hf_bad_token');
    await user.click(screen.getByRole('button', { name: 'Save' }));

    const alert1 = await screen.findByRole('alert');
    expect(alert1).toHaveTextContent('Hugging Face did not accept this token');
    expect(alert1).toHaveTextContent('Check that the token is active and has read access, then paste it again.');
    expect(input).toHaveAttribute('aria-invalid', 'true');

    await user.click(screen.getByRole('button', { name: 'Save' }));
    const alert2 = await screen.findByRole('alert');
    expect(alert2).toHaveTextContent(/unavailable/i);

    await user.click(screen.getByRole('button', { name: 'Save' }));
    const alert3 = await screen.findByRole('alert');
    expect(alert3).toHaveTextContent(/Hugging Face Hub/i);
  });

  it('redirects to /login on 401 and displays error on 403', async () => {
    const user = userEvent.setup();
    let mode: '401' | '403' = '403';

    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'csrf-403' });
      if (url === '/api/auth/hf-token' && (!init?.method || init.method === 'GET')) {
        if (mode === '401') {
          return jsonResponse({ detail: { code: 'not_authenticated', message: 'No session' } }, 401);
        }
        return jsonResponse({ isSet: false }, 200);
      }
      if (url === '/api/auth/hf-token' && init?.method === 'PUT') {
        return jsonResponse({ detail: { code: 'forbidden', message: 'Forbidden' } }, 403);
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    const first = renderSettingsPage();
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    await user.type(await screen.findByLabelText('Access token'), 'hf_valid_token');
    await user.click(screen.getByRole('button', { name: 'Save' }));

    expect(await screen.findByRole('alert')).toBeInTheDocument();
    first.unmount();

    mode = '401';
    renderSettingsPage();
    expect(await screen.findByText('Login page')).toBeInTheDocument();
  });

  it('shows a rate limit message on 429 when saving the token', async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'csrf-429' });
      if (url === '/api/auth/hf-token' && (!init?.method || init.method === 'GET')) {
        return jsonResponse({ isSet: false });
      }
      if (url === '/api/auth/hf-token' && init?.method === 'PUT') {
        return jsonResponse(
          { detail: { code: 'too_many_attempts', message: 'Too many attempts' } },
          429,
        );
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderSettingsPage();
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    await user.type(await screen.findByLabelText('Access token'), 'hf_valid_token');
    await user.click(screen.getByRole('button', { name: 'Save' }));

    expect(await screen.findByText('Too many attempts')).toBeInTheDocument();
  });

  it('switches between Account/Token and Inference profiles sections via tabs, arrow keys, and ?section=inference-profiles', async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'csrf-sec' });
      if (url === '/api/auth/hf-token' && (!init?.method || init.method === 'GET')) {
        return jsonResponse({ isSet: false }, 200);
      }
      if (url === '/api/lab/engines') return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/inference-profiles')) {
        return jsonResponse({ items: [], total: 0 });
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderSettingsPage('/settings');

    const accountTab = await screen.findByRole('tab', { name: 'Account e token' });
    const profilesTab = screen.getByRole('tab', { name: 'Profili di inferenza' });
    expect(accountTab).toHaveAttribute('aria-selected', 'true');
    expect(profilesTab).toHaveAttribute('aria-selected', 'false');

    await user.click(profilesTab);
    expect(profilesTab).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByTestId('settings-location')).toHaveTextContent(
      '/settings?section=inference-profiles',
    );
    expect(
      await screen.findByRole('heading', { name: 'Profili di inferenza' }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole('radio', { name: 'EN' }));
    const enProfilesTab = screen.getByRole('tab', { name: 'Inference profiles' });
    expect(enProfilesTab).toHaveAttribute('aria-selected', 'true');
    expect(
      await screen.findByRole('heading', { name: 'Inference profiles' }),
    ).toBeInTheDocument();

    enProfilesTab.focus();
    await user.keyboard('{ArrowLeft}');
    await waitFor(() => {
      expect(screen.getByRole('tab', { name: 'Account & tokens' })).toHaveAttribute(
        'aria-selected',
        'true',
      );
    });
    expect(screen.getByTestId('settings-location')).toHaveTextContent('/settings');
    expect(await screen.findByText('Not set')).toBeInTheDocument();
  });

  it('opens Inference profiles directly when navigated to /settings?section=inference-profiles', async () => {
    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/lab/engines') return jsonResponse({ items: [], total: 0 });
      if (url.startsWith('/api/lab/inference-profiles')) {
        return jsonResponse({ items: [], total: 0 });
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });

    renderSettingsPage('/settings?section=inference-profiles');

    expect(
      await screen.findByRole('tab', { name: 'Profili di inferenza' }),
    ).toHaveAttribute('aria-selected', 'true');
    expect(
      await screen.findByRole('heading', { name: 'Profili di inferenza' }),
    ).toBeInTheDocument();
  });
});
