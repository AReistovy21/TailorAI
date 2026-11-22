import { fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '@/lib/http';
import { formatBytes, formatDate } from '@/features/setup/format';
import { en } from './en';
import { I18nProvider, LanguageSwitch, mapDomainErrorMessage, useT } from './index';
import { it as itDict } from './it';

function collectKeysAndLeaves(
  obj: unknown,
  prefix = '',
): { keys: string[]; leaves: Array<{ path: string; value: unknown }> } {
  const keys: string[] = [];
  const leaves: Array<{ path: string; value: unknown }> = [];

  if (obj !== null && typeof obj === 'object' && !Array.isArray(obj)) {
    for (const key of Object.keys(obj).sort()) {
      const nextPath = prefix ? `${prefix}.${key}` : key;
      const value = (obj as Record<string, unknown>)[key];
      keys.push(nextPath);
      if (value !== null && typeof value === 'object' && !Array.isArray(value)) {
        const nested = collectKeysAndLeaves(value, nextPath);
        keys.push(...nested.keys);
        leaves.push(...nested.leaves);
      } else {
        leaves.push({ path: nextPath, value });
      }
    }
  }

  return { keys, leaves };
}

function SampleConsumer() {
  const t = useT();
  return (
    <div>
      <LanguageSwitch />
      <p data-testid="greeting">{t.auth.signInTitle}</p>
      <p data-testid="unknown-err">{t.errors.generic}</p>
    </div>
  );
}

describe('i18n dictionaries and LanguageSwitch', () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.lang = 'en';
    document.title = 'TailorAI';
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('has identical keys in Italian and English dictionaries with no empty values', () => {
    const itFlat = collectKeysAndLeaves(itDict);
    const enFlat = collectKeysAndLeaves(en);

    expect(itFlat.keys).toEqual(enFlat.keys);

    for (const { path, value } of [...itFlat.leaves, ...enFlat.leaves]) {
      expect(typeof value, `Leaf ${path} must be a string`).toBe('string');
      expect((value as string).trim().length, `Leaf ${path} must not be empty`).toBeGreaterThan(0);
    }
  });

  it('defaults to Italian, sets <html lang> and <title>, and switches live via radio buttons and arrow keys', async () => {
    const user = userEvent.setup();
    render(
      <I18nProvider>
        <SampleConsumer />
      </I18nProvider>,
    );

    const group = screen.getByRole('radiogroup');
    expect(group).toBeInTheDocument();
    const itRadio = screen.getByRole('radio', { name: 'IT' });
    const enRadio = screen.getByRole('radio', { name: 'EN' });

    expect(itRadio).toHaveAttribute('aria-checked', 'true');
    expect(enRadio).toHaveAttribute('aria-checked', 'false');
    expect(document.documentElement.lang).toBe('it');
    expect(document.title).toBe(itDict.common.documentTitle);
    expect(screen.getByTestId('greeting')).toHaveTextContent(itDict.auth.signInTitle);

    await user.click(enRadio);
    expect(enRadio).toHaveAttribute('aria-checked', 'true');
    expect(itRadio).toHaveAttribute('aria-checked', 'false');
    expect(document.documentElement.lang).toBe('en');
    expect(document.title).toBe(en.common.documentTitle);
    expect(screen.getByTestId('greeting')).toHaveTextContent(en.auth.signInTitle);

    enRadio.focus();
    fireEvent.keyDown(enRadio, { key: 'ArrowLeft' });
    expect(itRadio).toHaveAttribute('aria-checked', 'true');
    expect(itRadio).toHaveFocus();
    expect(document.documentElement.lang).toBe('it');

    fireEvent.keyDown(itRadio, { key: 'ArrowRight' });
    expect(enRadio).toHaveAttribute('aria-checked', 'true');
    expect(enRadio).toHaveFocus();
    expect(document.documentElement.lang).toBe('en');
  });

  it('persists the selected language in localStorage across remounts', async () => {
    const user = userEvent.setup();
    const first = render(
      <I18nProvider>
        <SampleConsumer />
      </I18nProvider>,
    );

    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(screen.getByTestId('greeting')).toHaveTextContent(en.auth.signInTitle);
    first.unmount();

    render(
      <I18nProvider>
        <SampleConsumer />
      </I18nProvider>,
    );

    expect(screen.getByRole('radio', { name: 'EN' })).toHaveAttribute('aria-checked', 'true');
    expect(screen.getByTestId('greeting')).toHaveTextContent(en.auth.signInTitle);
  });

  it('works without throwing when localStorage throws', async () => {
    const user = userEvent.setup();
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('Storage disabled');
    });
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('Storage disabled');
    });

    render(
      <I18nProvider>
        <SampleConsumer />
      </I18nProvider>,
    );

    expect(screen.getByRole('radio', { name: 'IT' })).toHaveAttribute('aria-checked', 'true');
    await user.click(screen.getByRole('radio', { name: 'EN' }));
    expect(screen.getByRole('radio', { name: 'EN' })).toHaveAttribute('aria-checked', 'true');
  });

  it('maps unknown server error codes to generic text in both languages without showing raw server message, and formats Intl sizes/dates per language', () => {
    const err = new ApiError({
      status: 500,
      code: 'unexpected_backend_fault',
      message: 'RAW_STACK_TRACE_LEAK',
    });

    const itMsg = mapDomainErrorMessage(err, itDict, itDict.errors.generic);
    const enMsg = mapDomainErrorMessage(err, en, en.errors.generic);

    expect(itMsg).toBe(itDict.errors.generic);
    expect(itMsg).not.toContain('RAW_STACK_TRACE_LEAK');
    expect(enMsg).toBe(en.errors.generic);
    expect(enMsg).not.toContain('RAW_STACK_TRACE_LEAK');

    expect(formatBytes(1_610_612_736, 'it', itDict)).toBe('1,5 GiB');
    expect(formatBytes(1_610_612_736, 'en', en)).toBe('1.5 GiB');
    expect(formatDate('2026-10-15T10:00:00Z', 'it', itDict)).not.toBe(
      formatDate('2026-10-15T10:00:00Z', 'en', en),
    );
  });
});
