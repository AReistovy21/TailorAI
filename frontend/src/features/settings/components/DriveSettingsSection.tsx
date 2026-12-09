import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Input } from '@/components/ui/input';
import { useJobStream } from '@/features/jobs/hooks/useJobStream';
import { LinkButton, SettingsGroup, SettingsSection } from '@/components/ui/settings-controls';
import { mapDomainErrorMessage, mapErrorCodeMessage, useLanguage, useT } from '@/lib/i18n';
import { searchLab, type SearchItem } from '@/lib/searchApi';
import { useDebouncedValue } from '@/lib/useDebouncedValue';
import { useLabQuery } from '@/lib/useLabQuery';
import {
  disconnectDrive,
  getDriveStatus,
  isGoogleAuthUrl,
  listDriveFolders,
  putDriveFolder,
  startDriveConnect,
  startDriveSync,
  type DriveFolderPage,
  type DriveStatus,
} from '../driveApi';

interface Crumb {
  id: string | null;
  name: string;
}

const INITIAL_FOLDER_LIMIT = 8;
const SHOW_MORE_STEP = 20;

/** Folder browser: search box, breadcrumb, short list (8 + 20 more), click into a folder, "use this folder" for the one shown. */
function FolderPicker({ onPicked }: { onPicked: (status: DriveStatus) => void }) {
  const t = useT();
  const [path, setPath] = useState<Crumb[]>([{ id: null, name: t.settings.drive.folderRoot }]);
  const [page, setPage] = useState<DriveFolderPage | null>(null);
  const [visibleCount, setVisibleCount] = useState(INITIAL_FOLDER_LIMIT);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [query, setQuery] = useState('');
  const debouncedQuery = useDebouncedValue(query.trim(), 300);
  const [searchResults, setSearchResults] = useState<SearchItem[] | null>(null);
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);

  const here = path[path.length - 1] as Crumb;
  const isSearchActive = debouncedQuery.length >= 2;

  const load = useCallback(
    async (parentId: string | null, pageToken: string | null, append: boolean) => {
      setLoading(true);
      setError(null);
      try {
        const next = await listDriveFolders(parentId, pageToken);
        setPage((prev) => (append && prev ? { ...next, items: [...prev.items, ...next.items] } : next));
      } catch (e) {
        setError(mapDomainErrorMessage(e, t, t.errors.generic));
      } finally {
        setLoading(false);
      }
    },
    [t],
  );

  useEffect(() => {
    setVisibleCount(INITIAL_FOLDER_LIMIT);
    void load(here.id, null, false);
  }, [here.id, load]);

  useEffect(() => {
    if (debouncedQuery.length < 2) {
      setSearchResults(null);
      setSearchLoading(false);
      setSearchError(null);
      return;
    }

    const controller = new AbortController();
    setSearchLoading(true);
    setSearchError(null);

    void searchLab({ q: debouncedQuery, scope: 'drive', type: 'folder' }, controller.signal)
      .then((res) => {
        if (controller.signal.aborted) return;
        setSearchResults(res.items);
        if (res.driveError) {
          setSearchError(mapErrorCodeMessage(res.driveError, t, t.errors.generic));
        }
      })
      .catch((e) => {
        if (controller.signal.aborted) return;
        setSearchError(mapDomainErrorMessage(e, t, t.errors.generic));
      })
      .finally(() => {
        if (!controller.signal.aborted) setSearchLoading(false);
      });

    return () => controller.abort();
  }, [debouncedQuery, t]);

  const selectFolder = async (driveId: string, name: string) => {
    setSaving(true);
    setError(null);
    setSearchError(null);
    try {
      onPicked(await putDriveFolder(driveId, name));
    } catch (e) {
      const msg = mapDomainErrorMessage(e, t, t.errors.generic);
      setError(msg);
      if (isSearchActive) setSearchError(msg);
      setSaving(false);
    }
  };

  const use = async () => {
    if (!here.id) return;
    await selectFolder(here.id, here.name);
  };

  const allItems = page?.items ?? [];
  const visibleItems = allItems.slice(0, visibleCount);
  const canShowMore = visibleCount < allItems.length || Boolean(page?.nextPageToken);

  const handleShowMore = () => {
    const nextCount = visibleCount + SHOW_MORE_STEP;
    setVisibleCount(nextCount);
    if (nextCount > allItems.length && page?.nextPageToken) {
      void load(here.id, page.nextPageToken, true);
    }
  };

  return (
    <div className="flex flex-col gap-2 rounded-lg border bg-card p-2" data-testid="drive-folder-picker">
      <Input
        type="search"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder={t.settings.drive.folderSearchPlaceholder}
        aria-label={t.settings.drive.folderSearchLabel}
        className="h-8 text-xs"
      />
      {query.trim().length === 1 ? (
        <p className="text-[11px] text-muted-foreground">{t.settings.drive.folderSearchMinChars}</p>
      ) : null}

      {isSearchActive ? (
        <>
          {searchError ? <p role="alert" className="text-xs text-error">{searchError}</p> : null}
          {searchLoading ? (
            <p role="status" className="text-xs text-muted-foreground/70">{t.settings.drive.folderSearching}</p>
          ) : null}
          {!searchLoading && !searchError && searchResults?.length === 0 ? (
            <p className="text-xs text-muted-foreground/70">{t.settings.drive.folderSearchEmpty}</p>
          ) : null}
          <ul className="flex flex-col">
            {searchResults?.map((f) => (
              <li key={f.id}>
                <button
                  type="button"
                  disabled={saving}
                  onClick={() => void selectFolder(f.id, f.name)}
                  className="flex w-full items-center justify-between gap-2 rounded-lg px-2 py-1.5 text-left text-xs hover:bg-muted disabled:opacity-50"
                >
                  <span className="truncate">{f.name}</span>
                  {f.parentName ? (
                    <span className="shrink-0 text-[11px] text-muted-foreground">{f.parentName}</span>
                  ) : null}
                </button>
              </li>
            ))}
          </ul>
        </>
      ) : (
        <>
          <nav aria-label={t.settings.drive.folderTitle} className="flex flex-wrap items-center gap-1 text-xs">
            {path.map((c, i) => (
              <span key={c.id ?? 'root'} className="flex items-center gap-1">
                {i > 0 ? <span aria-hidden="true">/</span> : null}
                {i < path.length - 1 ? (
                  <LinkButton onClick={() => setPath(path.slice(0, i + 1))}>{c.name}</LinkButton>
                ) : (
                  <span aria-current="location" className="text-muted-foreground">{c.name}</span>
                )}
              </span>
            ))}
          </nav>
          {error ? <p role="alert" className="text-xs text-error">{error}</p> : null}
          {loading ? <p role="status" className="text-xs text-muted-foreground/70">{t.settings.drive.folderLoading}</p> : null}
          {!loading && !error && allItems.length === 0 ? (
            <p className="text-xs text-muted-foreground/70">{t.settings.drive.folderEmpty}</p>
          ) : null}
          <ul className="flex flex-col">
            {visibleItems.map((f) => (
              <li key={f.id}>
                <button
                  type="button"
                  onClick={() => setPath([...path, { id: f.id, name: f.name }])}
                  className="w-full truncate rounded-lg px-2 py-1.5 text-left text-xs hover:bg-muted"
                >
                  {f.name}
                </button>
              </li>
            ))}
          </ul>
          <div className="flex gap-3">
            {canShowMore ? (
              <LinkButton disabled={loading} onClick={handleShowMore}>{t.settings.drive.folderShowMore}</LinkButton>
            ) : null}
            {here.id ? (
              <LinkButton disabled={saving} onClick={() => void use()}>
                {saving ? t.settings.drive.folderUsing : t.settings.drive.folderUse}
              </LinkButton>
            ) : null}
          </div>
        </>
      )}
    </div>
  );
}

function SyncProgress({ jobId, onDone }: { jobId: string; onDone: () => void }) {
  const t = useT();
  const job = useJobStream(jobId);
  useEffect(() => {
    if (job.isComplete) onDone();
  }, [job.isComplete, onDone]);
  if (job.isError) return <p role="alert" className="text-xs text-error">{job.error?.message}</p>;
  return (
    <p role="status" aria-live="polite" className="text-xs text-muted-foreground">
      {t.jobs.heading}: {Math.round(job.progress)}%{job.message ? ` · ${job.message}` : ''}
    </p>
  );
}

export function DriveSettingsSection() {
  const t = useT();
  const { language } = useLanguage();
  const d = t.settings.drive;
  const { data, status, errorMessage, refresh } = useLabQuery(getDriveStatus, t.errors.forbidden, d.loadError);
  const [override, setOverride] = useState<DriveStatus | null>(null);
  const [params, setParams] = useSearchParams();
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busy, setBusy] = useState<'connect' | 'sync' | 'disconnect' | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [changing, setChanging] = useState(false);
  const [jobId, setJobId] = useState<string | null>(null);

  const driveParam = params.get('drive');
  useEffect(() => {
    if (!driveParam) return;
    setNotice(
      driveParam === 'connected'
        ? { ok: true, text: d.noticeConnected }
        : { ok: false, text: mapErrorCodeMessage(params.get('code'), t, d.noticeError) },
    );
    const next = new URLSearchParams(params);
    ['drive', 'code', 'state'].forEach((k) => next.delete(k));
    setParams(next, { replace: true });
  }, [driveParam]); // eslint-disable-line react-hooks/exhaustive-deps -- run once per redirect

  const current = override ?? data;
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
      const { authorizationUrl } = await startDriveConnect();
      if (!isGoogleAuthUrl(authorizationUrl)) throw new Error('bad url');
      window.location.assign(authorizationUrl);
    });
  const sync = () => run('sync', async () => setJobId((await startDriveSync()).jobId));
  const disconnect = () =>
    run('disconnect', async () => {
      await disconnectDrive();
      setConfirming(false);
      setJobId(null);
      setOverride(null);
      await refresh();
    });
  const onSynced = useCallback(() => void refresh().then(() => setOverride(null)), [refresh]);

  const folder = current?.folder ?? null;
  const date = current?.lastSyncAt ? new Date(current.lastSyncAt).toLocaleString(language === 'it' ? 'it-IT' : 'en-US') : null;

  return (
    <SettingsSection id="drive-settings-heading" title={d.title} hint={d.description} testid="section-drive">
      {notice ? (
        <p role={notice.ok ? 'status' : 'alert'} className={notice.ok ? 'text-xs text-success' : 'text-xs text-error'}>{notice.text}</p>
      ) : null}
      {status === 'loading' && !current ? (
        <p role="status" className="text-xs text-muted-foreground/70">{d.loading}</p>
      ) : status === 'error' && !current ? (
        <div role="alert" className="flex flex-col gap-2 text-xs text-error">
          <p>{errorMessage}</p>
          <div><LinkButton onClick={() => void refresh()}>{t.common.retry}</LinkButton></div>
        </div>
      ) : current ? (
        <SettingsGroup label={d.title} testid="group-drive">
          {!current.configured ? (
            <p className="px-1 text-xs text-muted-foreground">{d.notConfigured}</p>
          ) : !current.connected ? (
            <div className="flex flex-col gap-2 px-1">
              <p className="text-xs text-muted-foreground">{d.notConnected}</p>
              <div><LinkButton disabled={busy !== null} onClick={() => void connect()}>{busy === 'connect' ? d.connecting : d.connect}</LinkButton></div>
            </div>
          ) : (
            <div className="flex flex-col gap-3 px-1">
              <p className="text-xs text-foreground">{d.connectedAs.replace('{email}', current.accountEmail ?? '')}</p>
              {current.canEdit ? (
                <p className="text-xs text-muted-foreground">{d.editAllowed}</p>
              ) : (
                <div className="flex flex-col gap-1">
                  <p className="text-xs text-muted-foreground">{d.editNotAllowed} {d.allowEditHint}</p>
                  <div><LinkButton disabled={busy !== null} onClick={() => void connect()}>{d.allowEdit}</LinkButton></div>
                </div>
              )}

              {folder ? (
                <div className="flex flex-wrap items-center gap-3 text-xs">
                  {folder.targetFolderId ? (
                    <Link to={`/files?folder=${folder.targetFolderId}`} className="underline-offset-2 hover:underline">
                      {d.folderOpenInFiles.replace('{name}', folder.name)}
                    </Link>
                  ) : (
                    <span>{folder.name}</span>
                  )}
                  <LinkButton tone="muted" onClick={() => setChanging((v) => !v)}>{d.folderChange}</LinkButton>
                </div>
              ) : (
                <p className="text-xs text-muted-foreground">{d.folderNone}</p>
              )}
              {!folder || changing ? (
                <FolderPicker onPicked={(s) => { setOverride(s); setChanging(false); }} />
              ) : null}

              {folder ? (
                <div className="flex flex-col gap-1">
                  <div className="flex items-center gap-3">
                    <LinkButton disabled={busy !== null} onClick={() => void sync()}>{busy === 'sync' ? d.syncing : d.syncNow}</LinkButton>
                    <span className="text-[11px] text-muted-foreground/70">{date ? d.lastSync.replace('{date}', date) : d.neverSynced}</span>
                  </div>
                  {jobId ? <SyncProgress jobId={jobId} onDone={onSynced} /> : null}
                </div>
              ) : null}

              {confirming ? (
                <div className="flex flex-wrap items-center gap-3 text-xs" role="group" aria-label={d.disconnect}>
                  <span>{d.disconnectConfirm}</span>
                  <LinkButton tone="danger" disabled={busy !== null} onClick={() => void disconnect()}>{busy === 'disconnect' ? d.disconnecting : d.disconnectConfirmButton}</LinkButton>
                  <LinkButton tone="muted" onClick={() => setConfirming(false)}>{d.cancel}</LinkButton>
                </div>
              ) : (
                <div><LinkButton tone="danger" onClick={() => setConfirming(true)}>{d.disconnect}</LinkButton></div>
              )}
            </div>
          )}
          {actionError ? <p role="alert" className="px-1 text-xs text-error">{actionError}</p> : null}
        </SettingsGroup>
      ) : null}
    </SettingsSection>
  );
}
