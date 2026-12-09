import { useCallback, useState } from 'react';
import { useLabQuery } from '@/lib/useLabQuery';
import { mapDomainErrorMessage, useLanguage, useT } from '@/lib/i18n';
import { approveAccount, listPending } from './api';

function timeAgo(iso: string, locale: string): string {
  const minutes = Math.round((new Date(iso).getTime() - Date.now()) / 60000);
  const rtf = new Intl.RelativeTimeFormat(locale, { numeric: 'auto' });
  if (Math.abs(minutes) < 60) return rtf.format(minutes, 'minute');
  if (Math.abs(minutes) < 1440) return rtf.format(Math.round(minutes / 60), 'hour');
  return rtf.format(Math.round(minutes / 1440), 'day');
}

export function ApprovalsPage() {
  const t = useT();
  const { language } = useLanguage();
  const { data, status, errorMessage, refresh } = useLabQuery(
    listPending,
    t.approvals.notAllowed,
    t.approvals.loadError,
  );
  const [busyEmail, setBusyEmail] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const approve = useCallback(
    async (email: string) => {
      setBusyEmail(email);
      setActionError(null);
      try {
        await approveAccount(email);
        await refresh();
      } catch (error) {
        setActionError(mapDomainErrorMessage(error, t, t.approvals.actionError));
      } finally {
        setBusyEmail(null);
      }
    },
    [refresh, t],
  );

  const items = data ?? [];
  return (
    <section aria-labelledby="approvals-heading" className="space-y-5">
      <header>
        <h1 id="approvals-heading" className="text-xl font-semibold text-ink">
          {t.approvals.heading}
        </h1>
        <p className="text-[13px] text-muted-foreground">{t.approvals.subtitle}</p>
      </header>

      {actionError ? (
        <p role="alert" className="text-[13px] text-danger">
          {actionError}
        </p>
      ) : null}

      {status === 'error' ? (
        <div role="alert" className="space-y-2 text-[13px] text-danger">
          <p>{errorMessage}</p>
          <button
            type="button"
            onClick={() => void refresh()}
            className="rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {t.common.retry}
          </button>
        </div>
      ) : status === 'loading' && data === null ? (
        <p role="status" className="text-[13px] text-muted-foreground">
          {t.approvals.loading}
        </p>
      ) : items.length === 0 ? (
        <p className="text-[13px] text-muted-foreground">{t.approvals.empty}</p>
      ) : (
        <ul aria-label={t.approvals.listLabel} className="space-y-2">
          {items.map((item) => (
            <li
              key={item.email}
              className="flex items-center justify-between gap-3 rounded-field border border-border bg-surface px-4 py-3"
            >
              <div className="min-w-0">
                <p className="truncate text-[13px] font-medium text-ink">{item.email}</p>
                <p className="text-[12px] text-muted-foreground">
                  {t.approvals.askedAgo} {timeAgo(item.createdAt, language)}
                </p>
              </div>
              <button
                type="button"
                disabled={busyEmail !== null}
                aria-label={`${t.approvals.approve} ${item.email}`}
                onClick={() => void approve(item.email)}
                className="rounded-control bg-primary px-3 py-1.5 text-[12.5px] font-semibold text-primary-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-surface disabled:opacity-50"
              >
                {busyEmail === item.email ? t.approvals.approving : t.approvals.approve}
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
