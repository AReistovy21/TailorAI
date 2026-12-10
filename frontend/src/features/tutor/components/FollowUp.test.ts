import { createElement } from 'react';
import { MemoryRouter } from 'react-router-dom';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '@/lib/http';

vi.mock('../api', async (orig) => ({ ...(await orig<typeof import('../api')>()), appendToReport: vi.fn() }));
vi.mock('@/features/files/api', () => ({ getContent: vi.fn() }));

import { getContent } from '@/features/files/api';
import { appendToReport, messageSchema } from '../api';
import { AppendToReportButton } from './AppendToReportButton';
import { ReportPanel } from './ReportPanel';
import { TutorDock } from './TutorDock';

const appendMock = vi.mocked(appendToReport);

function button(appended: boolean, onAppended = vi.fn()) {
  render(createElement(AppendToReportButton, { chatId: 'c1', messageId: 'm1', appended, onAppended, onOpenReport: vi.fn() }));
  return onAppended;
}

beforeEach(() => {
  appendMock.mockReset();
});

describe('messageSchema', () => {
  it('defaults followUp and appended to false', () => {
    const m = messageSchema.parse({ id: '1', role: 'assistant', content: 'x', citations: [], createdAt: 'now' });
    expect([m.followUp, m.appended]).toEqual([false, false]);
  });
});

describe('AppendToReportButton', () => {
  it('click calls the endpoint and reports the message as appended', async () => {
    appendMock.mockResolvedValue({ fileId: 'f', title: 't', updatedAt: 'now' });
    const onAppended = button(false);
    fireEvent.click(screen.getByRole('button', { name: 'Aggiungi al report' }));
    await waitFor(() => expect(onAppended).toHaveBeenCalledWith('m1'));
    expect(appendMock).toHaveBeenCalledWith('c1', 'm1');
  });

  it('appended true renders the disabled done state with an open link', () => {
    button(true);
    expect(screen.getByRole('button', { name: 'Aggiunto al report' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Apri il report' })).toBeInTheDocument();
  });

  it.each([
    ['no_report', 'Questa chat non ha un report a cui aggiungere.'],
    ['already_appended', 'Questa risposta è già nel report.'],
    ['report_too_large', 'Il report diventerebbe troppo grande: non posso aggiungere altro.'],
  ])('maps the %s error', async (code, text) => {
    appendMock.mockImplementation(async () => {
      throw new ApiError({ status: 409, code, message: 'x' });
    });
    button(false);
    fireEvent.click(screen.getByRole('button', { name: 'Aggiungi al report' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(text);
  });
});

function dock(followUp: boolean, onSend = vi.fn(), mode: 'research' | 'tutor' = 'research') {
  render(
    createElement(TutorDock, {
      busy: false, question: null, onSend, onStop: vi.fn(), onSubmitAnswer: vi.fn(), totalTokens: 0,
      configuredProviders: [], selectedModel: null, onModelChange: vi.fn(), mode, onModeChange: vi.fn(),
      effort: null, onEffortChange: vi.fn(), followUp,
    }),
  );
  return onSend;
}

describe('TutorDock follow-up chips', () => {
  it('shows the chips and placeholder after a report and sends the chip text', () => {
    const onSend = dock(true);
    expect(screen.getByPlaceholderText(/Fai una domanda sul report/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Cosa manca in questo report?' }));
    expect(onSend).toHaveBeenCalledWith('Cosa manca in questo report?');
  });

  it('shows nothing without a report or outside research mode', () => {
    dock(false);
    expect(screen.queryByRole('button', { name: 'Cosa manca in questo report?' })).toBeNull();
  });

  it('shows nothing in tutor mode even with a report', () => {
    dock(true, vi.fn(), 'tutor');
    expect(screen.queryByRole('button', { name: 'Cosa manca in questo report?' })).toBeNull();
  });
});

describe('ReportPanel', () => {
  it('reloads the Markdown when the version changes', async () => {
    vi.mocked(getContent).mockResolvedValue('# a');
    const report = { fileId: 'f', title: 'R', path: 'R.md' };
    const el = (version: number) =>
      createElement(MemoryRouter, null, createElement(ReportPanel, { report, onClose: vi.fn(), version }));
    const { rerender } = render(el(0));
    await waitFor(() => expect(getContent).toHaveBeenCalledTimes(1));
    rerender(el(1));
    await waitFor(() => expect(getContent).toHaveBeenCalledTimes(2));
  });
});
