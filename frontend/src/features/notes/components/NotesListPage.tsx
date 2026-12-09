// Layout in the look of LearnHarness lists and empty states (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { EmptyState, ErrorLine, EYEBROW, Notice, PageHeader } from '@/components/ui/page-kit';
import { putDriveFolder } from '@/features/settings/driveApi';
import { getLocale, mapDomainErrorMessage, mapErrorCodeMessage, useLanguage, useT } from '@/lib/i18n';
import { isSafeDriveUrl, searchLab, type SearchItem, type SearchResponse } from '@/lib/searchApi';
import { useDebouncedValue } from '@/lib/useDebouncedValue';
import { useLabQuery } from '@/lib/useLabQuery';
import { listNotes } from '../api';
import { OriginIcon } from './OriginIcon';

const PAGE_SIZE = 20;

function localItemHref(item: SearchItem): string {
  if (item.type === 'folder') return `/files?folder=${item.id}`;
  if (item.type === 'file') return `/files?open=${item.id}`;
  return `/notes/${item.id}`;
}

export function NotesListPage() {
  const t = useT();
  const { language } = useLanguage();
  const [offset, setOffset] = useState(0);

  const [query, setQuery] = useState('');
  const debouncedQuery = useDebouncedValue(query.trim(), 300);
  const [searchTick, setSearchTick] = useState(0);
  const [searchData, setSearchData] = useState<SearchResponse | null>(null);
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [syncingFolderId, setSyncingFolderId] = useState<string | null>(null);
  const [syncedFolderId, setSyncedFolderId] = useState<string | null>(null);
  const [syncError, setSyncError] = useState<string | null>(null);

  const fetcher = useCallback(() => listNotes(PAGE_SIZE, offset), [offset]);
  const { data, status, errorMessage, refresh } = useLabQuery(
    fetcher,
    t.errors.forbidden,
    t.notes.loadError,
  );

  useEffect(() => {
    if (debouncedQuery.length < 2) {
      setSearchData(null);
      setSearchLoading(false);
      setSearchError(null);
      return;
    }

    const controller = new AbortController();
    setSearchLoading(true);
    setSearchError(null);

    void searchLab({ q: debouncedQuery, scope: 'all', type: 'all' }, controller.signal)
      .then((res) => {
        if (controller.signal.aborted) return;
        setSearchData(res);
      })
      .catch((e) => {
        if (controller.signal.aborted) return;
        setSearchError(mapDomainErrorMessage(e, t, t.notes.searchError));
      })
      .finally(() => {
        if (!controller.signal.aborted) setSearchLoading(false);
      });

    return () => controller.abort();
  }, [debouncedQuery, searchTick, t]);

  const handleUseSyncFolder = async (item: SearchItem) => {
    setSyncingFolderId(item.id);
    setSyncError(null);
    try {
      await putDriveFolder(item.id, item.name);
      setSyncedFolderId(item.id);
    } catch (e) {
      setSyncError(mapDomainErrorMessage(e, t, t.errors.generic));
    } finally {
      setSyncingFolderId(null);
    }
  };

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const hasPrev = offset > 0;
  const hasNext = offset + PAGE_SIZE < total;

  const trimmedQuery = query.trim();
  const isSearchMode = trimmedQuery.length > 0 && debouncedQuery.length >= 2;
  const localResults = searchData?.items.filter((i) => i.source === 'local') ?? [];
  const driveResults = searchData?.items.filter((i) => i.source === 'drive') ?? [];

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

      <div className="space-y-1">
        <Input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={t.notes.searchPlaceholder}
          aria-label={t.notes.searchLabel}
        />
        {trimmedQuery.length === 1 ? (
          <p className="text-xs text-muted-foreground">{t.notes.searchMinChars}</p>
        ) : null}
      </div>

      {isSearchMode ? (
        <div className="space-y-5">
          {searchLoading ? (
            <p role="status" className="text-xs text-muted-foreground/70">
              {t.notes.searchLoading}
            </p>
          ) : searchError ? (
            <ErrorLine
              message={searchError}
              retryLabel={t.common.retry}
              onRetry={() => setSearchTick((n) => n + 1)}
            />
          ) : searchData ? (
            <>
              {!searchData.driveConnected ? (
                <p className="text-xs text-muted-foreground">
                  {t.notes.searchDriveNotConnected}{' '}
                  <Link to="/settings" className="text-foreground underline-offset-2 hover:underline">
                    {t.notes.searchOpenSettings}
                  </Link>
                </p>
              ) : null}

              {searchData.driveError ? (
                <Notice role="status">
                  {mapErrorCodeMessage(searchData.driveError, t, t.notes.searchError)}
                </Notice>
              ) : null}

              {syncError ? <Notice role="alert">{syncError}</Notice> : null}

              {localResults.length === 0 && driveResults.length === 0 ? (
                <EmptyState title={t.notes.searchEmptyTitle} description={t.notes.searchEmptyDescription} />
              ) : (
                <div className="space-y-6">
                  {localResults.length > 0 ? (
                    <div className="space-y-2">
                      <h2 className={`px-3 ${EYEBROW}`}>{t.notes.searchGroupLocal}</h2>
                      <ul className="flex flex-col gap-1">
                        {localResults.map((item) => (
                          <li key={`local-${item.id}`}>
                            <Link
                              to={localItemHref(item)}
                              className="flex items-center justify-between gap-4 rounded-lg px-3 py-2 transition-colors hover:bg-accent/50"
                            >
                              <span className="flex min-w-0 items-center gap-2">
                                <OriginIcon origin="local" />
                                <span className="truncate text-sm">{item.name}</span>
                              </span>
                              {item.parentName ? (
                                <span className="shrink-0 text-xs text-muted-foreground">{item.parentName}</span>
                              ) : null}
                            </Link>
                          </li>
                        ))}
                      </ul>
                    </div>
                  ) : null}

                  {driveResults.length > 0 ? (
                    <div className="space-y-2">
                      <h2 className={`px-3 ${EYEBROW}`}>{t.notes.searchGroupDrive}</h2>
                      <ul className="flex flex-col gap-1">
                        {driveResults.map((item) => {
                          const safeUrl = isSafeDriveUrl(item.webUrl) ? item.webUrl : null;
                          const isSyncing = syncingFolderId === item.id;
                          const isSynced = syncedFolderId === item.id;

                          return (
                            <li
                              key={`drive-${item.id}`}
                              className="flex items-center justify-between gap-4 rounded-lg px-3 py-2 transition-colors hover:bg-accent/50"
                            >
                              <span className="flex min-w-0 items-center gap-2">
                                <OriginIcon origin="drive" />
                                <Link
                                  to={item.type === 'folder' ? `/drive?folder=${encodeURIComponent(item.id)}` : `/drive?open=${encodeURIComponent(item.id)}`}
                                  className="truncate text-sm hover:underline"
                                >
                                  {item.name}
                                </Link>
                                {item.parentName ? (
                                  <span className="shrink-0 text-xs text-muted-foreground">{item.parentName}</span>
                                ) : null}
                              </span>
                              <span className="flex shrink-0 items-center gap-2">
                                {item.type === 'folder' ? (
                                  <Button
                                    type="button"
                                    variant="outline"
                                    size="xs"
                                    disabled={isSyncing}
                                    onClick={() => void handleUseSyncFolder(item)}
                                  >
                                    {isSyncing
                                      ? t.notes.searchUsingSyncFolder
                                      : isSynced
                                        ? t.notes.searchSyncFolderSaved
                                        : t.notes.searchUseSyncFolder}
                                  </Button>
                                ) : null}
                                {safeUrl ? (
                                  <a
                                    href={safeUrl}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="text-xs text-muted-foreground underline-offset-2 hover:text-foreground hover:underline"
                                  >
                                    {t.notes.searchOpenInDrive}
                                  </a>
                                ) : null}
                              </span>
                            </li>
                          );
                        })}
                      </ul>
                    </div>
                  ) : null}
                </div>
              )}
            </>
          ) : null}
        </div>
      ) : status === 'error' ? (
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
                    <OriginIcon origin={note.sourceKind === 'drive' ? 'drive' : 'local'} />
                    <span className="truncate text-sm">{note.title}</span>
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
