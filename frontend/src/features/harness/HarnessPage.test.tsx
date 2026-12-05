import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { clearCsrfToken } from '@/lib/http';
import { I18nProvider, LanguageSwitch } from '@/lib/i18n';
import { HarnessPage } from './HarnessPage';

const ENGINES_FIXTURE = {
  items: [
    {
      name: 'llama.cpp',
      version: 'b4123',
      installed: true,
      memoryOverheadBytes: 1073741824,
      weightFormats: ['F16', 'Q4_K_M'],
      kvCacheTypes: ['f16', 'q8_0'],
      minGpuArch: {},
      maxTokenProbabilities: 128,
      supportsToolCalls: true,
      cudaGraphs: true,
    },
  ],
  total: 1,
};

const MACHINES_FIXTURE = {
  items: [
    {
      id: '00000000-0000-0000-0000-000000000001',
      name: 'Local Workstation',
      isLocal: true,
      status: 'online' as const,
      hardware: {
        os: 'Linux',
        osVersion: '6.8',
        cpuCount: 16,
        ramTotalBytes: 34359738368,
        diskFreeBytes: 100000000000,
        gpus: [],
      },
    },
  ],
  total: 1,
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function LocationProbe() {
  const location = useLocation();
  return <div data-testid="harness-location">{`${location.pathname}${location.search}`}</div>;
}

function renderHarnessPage(initialEntry = '/harness') {
  return render(
    <I18nProvider>
      <LanguageSwitch />
      <MemoryRouter initialEntries={[initialEntry]}>
        <LocationProbe />
        <Routes>
          <Route path="/harness" element={<HarnessPage />} />
          <Route path="/login" element={<div>Login page</div>} />
        </Routes>
      </MemoryRouter>
    </I18nProvider>,
  );
}

describe('HarnessPage (P7.4 navigation)', () => {
  let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    clearCsrfToken();
    localStorage.clear();
    fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal('fetch', fetchMock);
    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url === '/api/auth/csrf') return jsonResponse({ csrfToken: 'csrf-harness' });
      if (url === '/api/lab/engines') return jsonResponse(ENGINES_FIXTURE);
      if (url === '/api/lab/machines') return jsonResponse(MACHINES_FIXTURE);
      if (url.startsWith('/api/lab/sandbox')) {
        return jsonResponse({
          available: true,
          runtime: 'podman',
          imagePresent: true,
          rootless: true,
          reason: null,
        });
      }
      if (url.startsWith('/api/lab/')) {
        return jsonResponse({ items: [], total: 0 });
      }
      return jsonResponse({ detail: { code: 'not_found', message: 'Not found' } }, 404);
    });
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('defaults to the Prova tab rendering FirstAnswerPage and switches tabs with ?tab=prova / ?tab=verifica and arrow keys', async () => {
    const user = userEvent.setup();
    renderHarnessPage('/harness');

    expect(await screen.findByRole('heading', { name: 'Harness' })).toBeInTheDocument();

    const provaTab = screen.getByRole('tab', { name: 'Prova' });
    const verificaTab = screen.getByRole('tab', { name: 'Verifica' });
    expect(provaTab).toHaveAttribute('aria-selected', 'true');
    expect(verificaTab).toHaveAttribute('aria-selected', 'false');
    expect(screen.getByRole('tabpanel')).toBeInTheDocument();
    expect(await screen.findByRole('heading', { name: 'Prima risposta' })).toBeInTheDocument();

    // Switch via click to Verifica
    await user.click(verificaTab);
    expect(verificaTab).toHaveAttribute('aria-selected', 'true');
    expect(provaTab).toHaveAttribute('aria-selected', 'false');
    expect(screen.getByTestId('harness-location')).toHaveTextContent('/harness?tab=verifica');
    expect(
      await screen.findByRole('heading', { name: 'Verifica e generazione controllata' }),
    ).toBeInTheDocument();

    // Switch inner verification tab (?vtab=generate) without clashing with ?tab=verifica
    const generateInnerTab = screen.getByRole('tab', { name: 'Generazione verificata' });
    await user.click(generateInnerTab);
    expect(generateInnerTab).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByTestId('harness-location')).toHaveTextContent(
      '/harness?tab=verifica&vtab=generate',
    );

    // Language switch updates labels live
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(screen.getByRole('tab', { name: 'Try' })).toBeInTheDocument();
    const enVerificationTab = screen.getByRole('tab', { name: 'Verification' });
    expect(enVerificationTab).toHaveAttribute('aria-selected', 'true');

    // ArrowLeft moves focus and activates Try (?tab=prova), clearing vtab
    enVerificationTab.focus();
    await user.keyboard('{ArrowLeft}');
    await waitFor(() => {
      expect(screen.getByRole('tab', { name: 'Try' })).toHaveAttribute('aria-selected', 'true');
    });
    expect(screen.getByRole('tab', { name: 'Try' })).toHaveFocus();
    expect(screen.getByTestId('harness-location')).toHaveTextContent('/harness?tab=prova');
    expect(await screen.findByRole('heading', { name: 'First answer' })).toBeInTheDocument();

    // ArrowRight moves focus back to Verification (?tab=verifica)
    await user.keyboard('{ArrowRight}');
    await waitFor(() => {
      expect(screen.getByRole('tab', { name: 'Verification' })).toHaveAttribute(
        'aria-selected',
        'true',
      );
    });
    expect(screen.getByRole('tab', { name: 'Verification' })).toHaveFocus();
    expect(screen.getByTestId('harness-location')).toHaveTextContent('/harness?tab=verifica');
  });

  it('opens directly on VerificationPage and inner vtab when URL is /harness?tab=verifica&vtab=generate', async () => {
    renderHarnessPage('/harness?tab=verifica&vtab=generate');

    expect(await screen.findByRole('tab', { name: 'Verifica' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    expect(screen.getByRole('tab', { name: 'Generazione verificata' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    expect(await screen.findByRole('heading', { name: 'Generazione verificata' })).toBeInTheDocument();
  });
});
