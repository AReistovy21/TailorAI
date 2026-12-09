import { File, FileText, Folder, Image } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { EmptyState, ErrorLine } from '@/components/ui/page-kit';
import { Button } from '@/components/ui/button';
import { fileErrorMessage, formatSize } from '@/features/files/errors';
import { VaultResultPanel } from '@/features/files/components/VaultResultPanel';
import type { VaultResult } from '@/features/files/api';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useLanguage, useT } from '@/lib/i18n';
import { setShellTitle } from '@/lib/shellTitle';
import { browseDrive, getDriveFile, importDriveVault, type DriveBrowsePage, type DriveEntry, type DriveKind } from '../api';
import { DriveViewer } from './DriveViewer';

export interface Crumb {
  id: string | null;
  name: string;
}

const ICONS: Record<DriveKind, typeof File> = { folder: Folder, markdown: FileText, text: FileText, doc: FileText, image: Image, pdf: File, other: File };

/** The path goes to the shell's top bar (no portal); the page keeps an invisible heading. */
export function useDriveTitle(crumbs: Crumb[] | null): void {
  const t = useT();
  useEffect(() => {
    const chain = crumbs ?? [];
    setShellTitle(
      <nav aria-label={t.driveBrowser.breadcrumbLabel} className="flex items-center gap-x-2 truncate">
        {[{ id: null, name: t.driveBrowser.heading } as Crumb, ...chain].map((c, i, all) => (
          <span key={`${c.id ?? 'root'}-${i}`} className="flex items-center gap-2">
            {i > 0 && <span aria-hidden className="text-muted-foreground">/</span>}
            {i === all.length - 1 ? (
              <span aria-current="page">{c.name}</span>
            ) : (
              <Link to={c.id ? `/drive?folder=${encodeURIComponent(c.id)}` : '/drive'} className="text-muted-foreground hover:text-foreground">{c.name}</Link>
            )}
          </span>
        ))}
      </nav>,
    );
    return () => setShellTitle(null);
  }, [crumbs, t]);
}

function FolderView({ folderId }: { folderId: string | null }) {
  const t = useT();
  const d = t.driveBrowser;
  const { language } = useLanguage();
  const [page, setPage] = useState<DriveBrowsePage | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  const [crumbs, setCrumbs] = useState<Crumb[] | null>(null);
  const [reload, setReload] = useState(0);
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState<VaultResult | null>(null);
  const [importError, setImportError] = useState<string | null>(null);

  useDriveTitle(crumbs);

  useEffect(() => {
    let live = true;
    setCrumbs(null);
    if (folderId) {
      getDriveFile(folderId)
        .then((m) => live && setCrumbs([...m.path, { id: m.entry.id, name: m.entry.name }]))
        .catch(() => undefined); // the title falls back to the root; the list shows the real error
    }
    return () => {
      live = false;
    };
  }, [folderId]);

  const load = useCallback(
    async (token: string | null, isLive: () => boolean) => {
      setLoading(true);
      setError(null);
      try {
        const next = await browseDrive(folderId, token);
        if (isLive()) setPage((prev) => (token && prev ? { ...next, items: [...prev.items, ...next.items] } : next));
      } catch (e) {
        if (isLive()) setError(e);
      } finally {
        if (isLive()) setLoading(false);
      }
    },
    [folderId],
  );

  useEffect(() => {
    let live = true;
    setPage(null);
    void load(null, () => live);
    return () => {
      live = false;
    };
  }, [load, reload]);

  useEffect(() => {
    setImportResult(null);
    setImportError(null);
  }, [folderId]);

  const runImport = async () => {
    if (!folderId) return;
    setImporting(true);
    setImportResult(null);
    setImportError(null);
    try {
      setImportResult(await importDriveVault(folderId, null));
    } catch (e) {
      setImportError(fileErrorMessage(e, t, t.files.actionError));
    } finally {
      setImporting(false);
    }
  };

  const code = error instanceof ApiError ? error.code : null;
  const items = page?.items ?? [];
  const date = (e: DriveEntry) => (e.modifiedTime ? new Date(e.modifiedTime).toLocaleDateString(language === 'it' ? 'it-IT' : 'en-US') : '');

  if (code === 'drive_not_configured') return <EmptyState title={d.notConfigured} description="" />;
  if (code === 'drive_not_connected')
    return (
      <div className="space-y-2 py-10 text-center">
        <p className="text-sm">{d.notConnected}</p>
        <Link to="/settings" className="text-xs underline-offset-2 hover:underline">{d.goToSettings}</Link>
      </div>
    );
  if (error) return <ErrorLine message={mapDomainErrorMessage(error, t, d.loadError)} retryLabel={t.common.retry} onRetry={() => setReload((n) => n + 1)} />;
  if (loading && items.length === 0) return <p role="status" className="text-xs text-muted-foreground/70">{d.loading}</p>;
  if (items.length === 0) return <EmptyState title={d.emptyTitle} description={d.emptyDescription} />;

  return (
    <div className="space-y-3">
      {folderId ? (
        <div className="space-y-2">
          <Button variant="outline" size="sm" disabled={importing} onClick={() => void runImport()}>
            {d.importVault}
          </Button>
          {importing ? <p role="status" className="text-xs text-muted-foreground">{t.files.vault.busy}</p> : null}
          {importError ? <p role="alert" className="text-sm text-destructive">{importError}</p> : null}
          {importResult ? (
            <>
              <VaultResultPanel result={importResult} />
              <Link to="/files" className="text-xs underline-offset-2 hover:underline">{d.openFiles}</Link>
            </>
          ) : null}
        </div>
      ) : null}
      <ul aria-label={d.listLabel} className="flex flex-col gap-1">
        {items.map((e) => {
          const Icon = ICONS[e.kind];
          return (
            <li key={e.id}>
              <Link
                to={e.kind === 'folder' ? `/drive?folder=${encodeURIComponent(e.id)}` : `/drive?open=${encodeURIComponent(e.id)}`}
                className="flex items-center justify-between gap-4 rounded-lg px-3 py-2 transition-colors hover:bg-accent/50"
              >
                <span className="flex min-w-0 items-center gap-2">
                  <Icon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
                  <span className="truncate text-sm">{e.name}</span>
                </span>
                <span className="shrink-0 text-xs text-muted-foreground">{[formatSize(e.size), date(e)].filter(Boolean).join(' · ')}</span>
              </Link>
            </li>
          );
        })}
      </ul>
      {page?.nextPageToken ? (
        <Button variant="ghost" size="sm" disabled={loading} onClick={() => void load(page.nextPageToken, () => true)}>
          {d.showMore}
        </Button>
      ) : null}
    </div>
  );
}

export function DrivePage() {
  const t = useT();
  const [params] = useSearchParams();
  const openId = params.get('open');
  const folderId = params.get('folder');
  return (
    <section aria-labelledby="drive-heading" className="space-y-4">
      <h1 id="drive-heading" className="sr-only">{t.driveBrowser.heading}</h1>
      {openId ? <DriveViewer entryId={openId} /> : <FolderView folderId={folderId} />}
    </section>
  );
}
