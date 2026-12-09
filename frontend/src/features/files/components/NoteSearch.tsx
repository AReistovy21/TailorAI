import { useEffect, useState, type ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { EmptyState, ErrorLine, EYEBROW, Notice } from '@/components/ui/page-kit';
import { putDriveFolder } from '@/features/settings/driveApi';
import { mapDomainErrorMessage, mapErrorCodeMessage, useT } from '@/lib/i18n';
import { isSafeDriveUrl, searchLab, type SearchItem, type SearchResponse } from '@/lib/searchApi';
import { useDebouncedValue } from '@/lib/useDebouncedValue';
import { OriginIcon } from './OriginIcon';

function localItemHref(item: SearchItem): string {
  return item.type === 'folder' ? `/files?folder=${item.id}` : `/files?open=${item.id}`;
}

/** Search box over local files and Google Drive; shows the results in place of `children` while a query is active. */
export function NoteSearch({ children }: { children: ReactNode }) {
  const t = useT();
  const [query, setQuery] = useState('');
  const debouncedQuery = useDebouncedValue(query.trim(), 300);
  const [searchTick, setSearchTick] = useState(0);
  const [searchData, setSearchData] = useState<SearchResponse | null>(null);
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [syncingFolderId, setSyncingFolderId] = useState<string | null>(null);
  const [syncedFolderId, setSyncedFolderId] = useState<string | null>(null);
  const [syncError, setSyncError] = useState<string | null>(null);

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
        if (!controller.signal.aborted) setSearchData(res);
      })
      .catch((e) => {
        if (!controller.signal.aborted) setSearchError(mapDomainErrorMessage(e, t, t.notes.searchError));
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

  const trimmedQuery = query.trim();
  const isSearchMode = trimmedQuery.length > 0 && debouncedQuery.length >= 2;
  const localResults = searchData?.items.filter((i) => i.source === 'local') ?? [];
  const driveResults = searchData?.items.filter((i) => i.source === 'drive') ?? [];

  return (
    <>
      <div className="space-y-1">
        <Input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={t.notes.searchPlaceholder}
          aria-label={t.notes.searchLabel}
        />
        {trimmedQuery.length === 1 ? <p className="text-xs text-muted-foreground">{t.notes.searchMinChars}</p> : null}
      </div>

      {!isSearchMode ? children : (
        <div className="space-y-5">
          {searchLoading ? (
            <p role="status" className="text-xs text-muted-foreground/70">{t.notes.searchLoading}</p>
          ) : searchError ? (
            <ErrorLine message={searchError} retryLabel={t.common.retry} onRetry={() => setSearchTick((n) => n + 1)} />
          ) : searchData ? (
            <>
              {!searchData.driveConnected ? (
                <p className="text-xs text-muted-foreground">
                  {t.notes.searchDriveNotConnected}{' '}
                  <Link to="/settings" className="text-foreground underline-offset-2 hover:underline">{t.notes.searchOpenSettings}</Link>
                </p>
              ) : null}
              {searchData.driveError ? (
                <Notice role="status">{mapErrorCodeMessage(searchData.driveError, t, t.notes.searchError)}</Notice>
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
                              {item.parentName ? <span className="shrink-0 text-xs text-muted-foreground">{item.parentName}</span> : null}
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
                                {item.parentName ? <span className="shrink-0 text-xs text-muted-foreground">{item.parentName}</span> : null}
                              </span>
                              <span className="flex shrink-0 items-center gap-2">
                                {item.type === 'folder' ? (
                                  <Button type="button" variant="outline" size="xs" disabled={isSyncing} onClick={() => void handleUseSyncFolder(item)}>
                                    {isSyncing ? t.notes.searchUsingSyncFolder : isSynced ? t.notes.searchSyncFolderSaved : t.notes.searchUseSyncFolder}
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
      )}
    </>
  );
}
