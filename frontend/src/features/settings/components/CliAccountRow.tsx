import { useEffect, useState, type FormEvent } from 'react';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { ApiError } from '@/lib/http';
import { LinkButton, ThinInput } from '@/components/ui/settings-controls';
import {
  cliCodeInputSchema,
  disconnectCliAccount,
  isAllowedLoginUrl,
  startCliLogin,
  submitCliLoginCode,
  type CliAccount,
  type CliLoginStart,
} from '../aiApi';

/** Claude Code / agy account of the current user: status, connect stepper, disconnect. */
export function CliAccountRow({ account, onChanged }: { account: CliAccount; onChanged: () => void }) {
  const t = useT();
  const { provider, installed, connected } = account;
  const [login, setLogin] = useState<CliLoginStart | null>(null);
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const codeId = `cli-code-${provider}`;

  useEffect(() => {
    if (login) document.getElementById(codeId)?.focus();
  }, [login, codeId]);

  const badge = !installed ? t.settings.ai.cliNotInstalled : connected ? t.settings.ai.cliConnected : t.settings.ai.cliNotConnected;
  const urlOk = login !== null && isAllowedLoginUrl(login.url);

  const close = () => {
    setLogin(null);
    setCode('');
    setError(null);
  };

  const run = async (action: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (e) {
      setError(mapDomainErrorMessage(e, t, t.errors.generic));
    } finally {
      setBusy(false);
    }
  };

  const connect = () =>
    run(async () => {
      setCode('');
      setLogin(await startCliLogin(provider));
    });

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const parsed = cliCodeInputSchema.safeParse({ code });
    if (!parsed.success || !login) {
      setError(t.settings.ai.cliCodeInvalid);
      return;
    }
    setCode('');
    void run(async () => {
      try {
        if (!(await submitCliLoginCode(provider, login.loginId, parsed.data.code))) {
          throw new ApiError({ status: 422, code: 'login_failed', message: '' });
        }
        close();
        onChanged();
      } catch (e) {
        if (e instanceof ApiError && e.code === 'login_failed') {
          // The pending login is spent: back to the Connect button to retry.
          setLogin(null);
          setError(t.settings.ai.cliLoginFailed);
          return;
        }
        throw e;
      }
    });
  };

  const disconnect = () =>
    run(async () => {
      await disconnectCliAccount(provider);
      setConfirming(false);
      onChanged();
    });

  return (
    <div data-testid={`cli-${provider}`} className="flex flex-col gap-1 rounded-sm px-1 py-1.5">
      <div className="flex items-center justify-between gap-3">
        <span className="font-ui text-xs text-foreground">{t.settings.ai.providers[provider]}</span>
        <span className="flex items-center gap-2">
          <span role="status" aria-live="polite" className="font-mono text-[11px] text-muted-foreground">
            {badge}
          </span>
          {installed && !connected && !login ? (
            <LinkButton disabled={busy} onClick={() => void connect()}>
              {t.settings.ai.cliConnect}
            </LinkButton>
          ) : null}
          {installed && connected && !confirming ? (
            <LinkButton tone="danger" disabled={busy} onClick={() => setConfirming(true)}>
              {t.settings.ai.cliDisconnect}
            </LinkButton>
          ) : null}
        </span>
      </div>
      <p className="text-[11px] text-muted-foreground/70">
        {provider === 'claude_code' ? t.settings.ai.claudeCodeNote : t.settings.ai.agyGeminiNote}
      </p>
      {confirming ? (
        <div role="alertdialog" aria-label={t.settings.ai.cliDisconnectConfirm} className="flex items-center gap-2 text-xs">
          <span>{t.settings.ai.cliDisconnectConfirm}</span>
          <LinkButton tone="danger" disabled={busy} onClick={() => void disconnect()}>
            {t.settings.ai.cliDisconnectYes}
          </LinkButton>
          <LinkButton tone="muted" onClick={() => setConfirming(false)}>
            {t.common.cancel}
          </LinkButton>
        </div>
      ) : null}
      {login ? (
        <form onSubmit={submit} noValidate className="flex flex-col gap-1.5 border-l border-border/60 pl-3">
          <p className="text-xs text-foreground">
            1.{' '}
            {urlOk ? (
              <a href={login.url} target="_blank" rel="noopener noreferrer" className="underline">
                {t.settings.ai.cliOpenSignIn}
              </a>
            ) : (
              <span role="alert" className="text-error">
                {t.settings.ai.cliUrlRefused}
              </span>
            )}
          </p>
          <p className="text-[11px] text-muted-foreground/70">
            {provider === 'agy_gemini' ? t.settings.ai.cliAgyStepNote : t.settings.ai.cliStepNote}
          </p>
          <div className="flex items-center gap-2">
            <label htmlFor={codeId} className="shrink-0 text-xs text-foreground">
              2. {t.settings.ai.cliCodeLabel}
            </label>
            <ThinInput
              id={codeId}
              type="text"
              autoComplete="off"
              spellCheck={false}
              maxLength={2048}
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/[\r\n]/g, ''))}
              className="flex-1"
            />
            <LinkButton type="submit" disabled={busy || !urlOk}>
              {t.settings.ai.cliSubmitCode}
            </LinkButton>
            <LinkButton tone="muted" onClick={close}>
              {t.common.cancel}
            </LinkButton>
          </div>
          <p className="text-[11px] text-muted-foreground/70">{t.settings.ai.cliExpiryHint}</p>
        </form>
      ) : null}
      {error ? (
        <p role="alert" className="text-xs text-error">
          {error}
        </p>
      ) : null}
    </div>
  );
}
