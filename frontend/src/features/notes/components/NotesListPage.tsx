import { useCallback, useState } from 'react';
import { FilePlus2, FileText, Upload } from 'lucide-react';
import { Link } from 'react-router-dom';
import { getLocale, useLanguage, useT } from '@/lib/i18n';
import { useLabQuery } from '@/lib/useLabQuery';
import { listNotes } from '../api';
import { SourceKindBadge } from './SourceKindBadge';

const PAGE_SIZE = 20;

export function NotesListPage() {
  const t = useT();
  const { language } = useLanguage();
  const [offset, setOffset] = useState(0);

  const fetcher = useCallback(() => listNotes(PAGE_SIZE, offset), [offset]);
  const { data, status, errorMessage, refresh } = useLabQuery(
    fetcher,
    t.errors.forbidden,
    t.notes.loadError,
  );

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const hasPrev = offset > 0;
  const hasNext = offset + PAGE_SIZE < total;

  const dateFormatter = new Intl.DateTimeFormat(getLocale(language), {
    dateStyle: 'medium',
    timeStyle: 'short',
  });

  return (
    <section aria-labelledby="notes-heading" className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <h1 id="notes-heading" className="text-xl font-semibold text-ink">
            {t.notes.heading}
          </h1>
          <p className="text-[13px] text-muted-foreground">{t.notes.subtitle}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Link
            to="/notes/import"
            className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 py-2 text-[13px] font-medium text-ink transition-colors hover:border-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Upload className="h-4 w-4 text-foreground" aria-hidden="true" />
            <span>{t.notes.importNotes}</span>
          </Link>
          <Link
            to="/notes/new"
            className="inline-flex items-center gap-1.5 rounded-control bg-primary px-3.5 py-2 text-[13px] font-semibold text-primary-foreground transition-colors hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <FilePlus2 className="h-4 w-4" aria-hidden="true" />
            <span>{t.notes.newNote}</span>
          </Link>
        </div>
      </header>

      {status === 'error' ? (
        <div role="alert" className="rounded-panel border border-border bg-surface p-5 space-y-3">
          <p className="text-[13px] text-danger">{errorMessage}</p>
          <button
            type="button"
            onClick={() => void refresh()}
            className="rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-[13px] text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {t.common.retry}
          </button>
        </div>
      ) : status === 'loading' && data === null ? (
        <p role="status" className="text-[13px] text-muted-foreground">
          {t.notes.loading}
        </p>
      ) : items.length === 0 ? (
        <div className="rounded-panel border border-border bg-surface p-8 text-center space-y-2">
          <FileText className="mx-auto h-7 w-7 text-muted-foreground" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-ink">{t.notes.emptyTitle}</h2>
          <p className="text-[13px] text-muted-foreground">{t.notes.emptyDescription}</p>
        </div>
      ) : (
        <div className="space-y-4">
          <ul aria-label={t.notes.listLabel} className="space-y-2">
            {items.map((note) => (
              <li key={note.id}>
                <Link
                  to={`/notes/${note.id}`}
                  className="flex items-center justify-between gap-4 rounded-field border border-border bg-surface px-4 py-3 transition-colors hover:border-borderRaised hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <div className="min-w-0 space-y-0.5">
                    <p className="truncate text-sm font-medium text-ink">{note.title}</p>
                    <p className="text-[12px] text-muted-foreground tabular-nums">
                      {t.notes.updatedLabel}: {dateFormatter.format(new Date(note.updatedAt))}
                    </p>
                  </div>
                  <SourceKindBadge sourceKind={note.sourceKind} />
                </Link>
              </li>
            ))}
          </ul>

          {total > PAGE_SIZE || offset > 0 ? (
            <div className="flex items-center justify-between gap-4 rounded-field border border-border bg-surface px-4 py-2.5">
              <span className="text-[12.5px] text-muted-foreground tabular-nums">
                {t.notes.totalLabel}: {total}
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={!hasPrev}
                  onClick={() => setOffset((prev) => Math.max(0, prev - PAGE_SIZE))}
                  className="rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-[12.5px] font-medium text-ink transition-colors hover:border-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-40"
                >
                  {t.common.previous}
                </button>
                <button
                  type="button"
                  disabled={!hasNext}
                  onClick={() => setOffset((prev) => prev + PAGE_SIZE)}
                  className="rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-[12.5px] font-medium text-ink transition-colors hover:border-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-40"
                >
                  {t.common.next}
                </button>
              </div>
            </div>
          ) : null}
        </div>
      )}
    </section>
  );
}
