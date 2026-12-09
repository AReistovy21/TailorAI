// Layout in the look of LearnHarness lists and empty states (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import { useCallback, useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { EmptyState, ErrorLine, EYEBROW, PageHeader } from '@/components/ui/page-kit';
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
    <section aria-labelledby="notes-heading" className="mx-auto max-w-3xl space-y-6">
      <PageHeader
        id="notes-heading"
        title={t.notes.heading}
        subtitle={t.notes.subtitle}
        actions={
          <>
            <Button asChild variant="outline" size="sm">
              <Link to="/notes/import">{t.notes.importNotes}</Link>
            </Button>
            <Button asChild size="sm">
              <Link to="/notes/new">{t.notes.newNote}</Link>
            </Button>
          </>
        }
      />

      {status === 'error' ? (
        <ErrorLine message={errorMessage ?? ''} retryLabel={t.common.retry} onRetry={() => void refresh()} />
      ) : status === 'loading' && data === null ? (
        <p role="status" className="text-xs text-muted-foreground/70">
          {t.notes.loading}
        </p>
      ) : items.length === 0 ? (
        <EmptyState title={t.notes.emptyTitle} description={t.notes.emptyDescription} />
      ) : (
        <div className="space-y-3">
          <div className={`flex items-center justify-between px-3 ${EYEBROW}`}>
            <span>{t.notes.editor.titleLabel}</span>
            <span>{t.notes.updatedLabel}</span>
          </div>
          <ul aria-label={t.notes.listLabel} className="flex flex-col gap-1">
            {items.map((note) => (
              <li key={note.id}>
                <Link
                  to={`/notes/${note.id}`}
                  className="flex items-center justify-between gap-4 rounded-lg px-3 py-2 transition-colors hover:bg-accent/50"
                >
                  <span className="flex min-w-0 items-center gap-2">
                    <span className="truncate text-sm">{note.title}</span>
                    <SourceKindBadge sourceKind={note.sourceKind} />
                  </span>
                  <span className="shrink-0 text-xs tabular-nums text-muted-foreground">
                    {dateFormatter.format(new Date(note.updatedAt))}
                  </span>
                </Link>
              </li>
            ))}
          </ul>

          {total > PAGE_SIZE || offset > 0 ? (
            <div className="flex items-center justify-between gap-4 px-3">
              <span className="text-xs tabular-nums text-muted-foreground">
                {t.notes.totalLabel}: {total}
              </span>
              <div className="flex items-center gap-2">
                <Button
                  variant="ghost"
                  size="xs"
                  disabled={!hasPrev}
                  onClick={() => setOffset((prev) => Math.max(0, prev - PAGE_SIZE))}
                >
                  {t.common.previous}
                </Button>
                <Button
                  variant="ghost"
                  size="xs"
                  disabled={!hasNext}
                  onClick={() => setOffset((prev) => prev + PAGE_SIZE)}
                >
                  {t.common.next}
                </Button>
              </div>
            </div>
          ) : null}
        </div>
      )}
    </section>
  );
}
