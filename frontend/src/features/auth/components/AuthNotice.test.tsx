import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { en } from '@/lib/i18n/en';
import { it as itDict } from '@/lib/i18n/it';
import { createCodeExpiredNotice, mapAuthErrorToNotice } from '../notice-mapping';
import { AuthNotice } from './AuthNotice';

describe('AuthNotice & error-code mapping (P1b.4 pass 2)', () => {
  it('maps every contract and OAuth error code in English and Italian', () => {
    expect(createCodeExpiredNotice(en)).toMatchObject({
      variant: 'error',
      title: 'This code has expired',
      description: 'Codes last 10 minutes. Request a new one and try again.',
    });
    expect(createCodeExpiredNotice(itDict)).toMatchObject({
      variant: 'error',
      title: 'Questo codice è scaduto',
    });

    expect(mapAuthErrorToNotice('too_many_wrong_codes', en)).toMatchObject({
      variant: 'error',
      title: 'Too many wrong codes',
    });

    expect(mapAuthErrorToNotice('too_many_attempts', en, { context: 'verify' })).toMatchObject({
      variant: 'error',
      title: 'Too many wrong codes',
    });

    expect(mapAuthErrorToNotice('email_not_verified', en)).toMatchObject({
      variant: 'warn',
      title: 'Email not verified yet',
      actionLabel: 'Enter code',
    });

    expect(
      mapAuthErrorToNotice('oauth_email_unverified', en, { provider: 'google' }),
    ).toMatchObject({
      variant: 'error',
      title: 'Google could not confirm your email',
    });

    expect(mapAuthErrorToNotice('oauth_failed', en, { provider: 'github' })).toMatchObject({
      variant: 'error',
      title: 'Sign-in with GitHub did not complete',
    });

    expect(mapAuthErrorToNotice('oauth_state_invalid', en)).toMatchObject({
      variant: 'error',
      title: 'Sign-in did not complete',
    });

    expect(mapAuthErrorToNotice('too_many_attempts', en, { context: 'login' })).toMatchObject({
      variant: 'warn',
      title: 'Too many attempts',
    });
  });

  it('never claims expired from a server error code and never leaks unknown error codes in either language', () => {
    const serverCodeExpired = mapAuthErrorToNotice('code_expired', en);
    expect(serverCodeExpired.title).not.toMatch(/expired/i);
    expect(serverCodeExpired.title).toBe(en.auth.notices.unknownTitle);

    const unknownEn = mapAuthErrorToNotice('internal_sql_traceback_xyz', en);
    expect(unknownEn.variant).toBe('error');
    expect(unknownEn.title).toBe(en.auth.notices.unknownTitle);
    expect(unknownEn.title).not.toContain('internal_sql_traceback_xyz');
    expect(unknownEn.description).not.toContain('internal_sql_traceback_xyz');

    const unknownIt = mapAuthErrorToNotice('internal_sql_traceback_xyz', itDict);
    expect(unknownIt.variant).toBe('error');
    expect(unknownIt.title).toBe(itDict.auth.notices.unknownTitle);
    expect(unknownIt.title).not.toContain('internal_sql_traceback_xyz');
  });

  it('renders amber banner with action and accessible live region', async () => {
    const user = userEvent.setup();
    const onAction = vi.fn();
    const notice = mapAuthErrorToNotice('email_not_verified', itDict);

    render(<AuthNotice notice={notice} onAction={onAction} />);

    const alert = screen.getByRole('alert');
    expect(alert).toHaveAttribute('aria-live', 'polite');
    expect(alert).toHaveTextContent(itDict.auth.notices.emailNotVerifiedTitle);

    await user.click(screen.getByRole('button', { name: itDict.auth.notices.enterCodeAction }));
    expect(onAction).toHaveBeenCalledTimes(1);
  });
});
