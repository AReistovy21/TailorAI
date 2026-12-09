import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { LinkButton, SettingsGroup, SettingsSection } from '@/components/ui/settings-controls';
import { mapDomainErrorMessage, mapErrorCodeMessage, useT } from '@/lib/i18n';
import { useLabQuery } from '@/lib/useLabQuery';
import { isGoogleAuthUrl } from '@/features/settings/driveApi';
import { disconnectCalendar, getCalendarStatus, startCalendarConnect, syncCalendar } from './api';

export function CalendarSettingsSection() {
  const t = useT();
  const c = t.settings.calendar;
  const { data, status, errorMessage, refresh } = useLabQuery(getCalendarStatus, t.errors.forbidden, c.loadError);
  const [params, setParams] = useSearchParams();
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);
  const [result, setResult] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busy, setBusy] = useState<'connect' | 'sync' | 'disconnect' | null>(null);

  const param = params.get('calendar');
  useEffect(() => {
    if (!param) return;
    setNotice(
      param === 'connected'
        ? { ok: true, text: c.noticeConnected }
        : { ok: false, text: mapErrorCodeMessage(params.get('code'), t, c.noticeError) },
    );
    const next = new URLSearchParams(params);
    ['calendar', 'code'].forEach((k) => next.delete(k));
    setParams(next, { replace: true });
  }, [param]); // eslint-disable-line react-hooks/exhaustive-deps -- once per redirect

  const run = async (kind: 'connect' | 'sync' | 'disconnect', fn: () => Promise<void>) => {
    setBusy(kind);
    setActionError(null);
    try {
      await fn();
    } catch (e) {
      setActionError(mapDomainErrorMessage(e, t, t.errors.generic));
    } finally {
      setBusy(null);
    }
  };
  const connect = () =>
    run('connect', async () => {
      const { authorizationUrl } = await startCalendarConnect();
      if (!isGoogleAuthUrl(authorizationUrl)) throw new Error(c.connectBadUrl);
      window.location.assign(authorizationUrl);
    });
  const sync = () =>
    run('sync', async () => {
      const r = await syncCalendar();
      setResult(c.syncResult.replace('{pushed}', String(r.pushed)).replace('{failed}', String(r.failed)));
    });
  const disconnect = () =>
    run('disconnect', async () => {
      await disconnectCalendar();
      setResult(null);
      await refresh();
    });

  if (data && !data.configured) return null;
  return (
    <SettingsSection id="calendar-settings-heading" title={c.title} hint={c.description} testid="section-calendar">
      {notice ? (
        <p role={notice.ok ? 'status' : 'alert'} className={notice.ok ? 'text-xs text-success' : 'text-xs text-error'}>{notice.text}</p>
      ) : null}
      {status === 'loading' && !data ? (
        <p role="status" className="text-xs text-muted-foreground/70">{c.loading}</p>
      ) : status === 'error' && !data ? (
        <div role="alert" className="flex flex-col gap-2 text-xs text-error">
          <p>{errorMessage}</p>
          <div><LinkButton onClick={() => void refresh()}>{t.common.retry}</LinkButton></div>
        </div>
      ) : data ? (
        <SettingsGroup label={c.title} testid="group-calendar">
          {!data.connected ? (
            <div className="flex flex-col gap-2 px-1">
              <p className="text-xs text-muted-foreground">{c.notConnected}</p>
              <div><LinkButton disabled={busy !== null} onClick={() => void connect()}>{busy === 'connect' ? c.connecting : c.connect}</LinkButton></div>
            </div>
          ) : (
            <div className="flex flex-col gap-3 px-1">
              <p className="text-xs text-foreground">{c.connectedAs.replace('{email}', data.accountEmail ?? '')}</p>
              <div className="flex items-center gap-3">
                <LinkButton disabled={busy !== null} onClick={() => void sync()}>{busy === 'sync' ? c.syncing : c.syncAll}</LinkButton>
                {result ? <span role="status" className="text-[11px] text-muted-foreground">{result}</span> : null}
              </div>
              <div><LinkButton tone="danger" disabled={busy !== null} onClick={() => void disconnect()}>{busy === 'disconnect' ? c.disconnecting : c.disconnect}</LinkButton></div>
            </div>
          )}
          {actionError ? <p role="alert" className="px-1 text-xs text-error">{actionError}</p> : null}
        </SettingsGroup>
      ) : null}
    </SettingsSection>
  );
}
