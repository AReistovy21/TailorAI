import { ArrowLeft } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { MarkdownView } from '@/components/ui/MarkdownView';
import { EmptyState, ErrorLine, Notice } from '@/components/ui/page-kit';
import { useT } from '@/lib/i18n';
import { useLabQuery } from '@/lib/useLabQuery';
import { getSharedContent, listSharedWithMe, saveSharedContent, type SharedEntry } from '../api';
import { fileErrorMessage } from '../errors';
import { useUnsavedGuard } from '../useUnsavedGuard';
import { AuthorLine } from './AuthorLine';
import { MarkdownEditor } from './MarkdownEditor';

/** List of what other people shared with me; `openId` opens one (md only: other kinds have no shared viewer yet). */
export function SharedWithMe({ openId, onOpen }: { openId: string | null; onOpen: (id: string | null) => void }) {
  const t = useT();
  const s = t.files.share;
  const fetcher = useCallback(() => listSharedWithMe(), []);
  const { data, status, errorMessage, refresh } = useLabQuery(fetcher, t.errors.forbidden, s.sharedLoadError);
  const permLabel = { r: s.permR, w: s.permW, rw: s.permRW };
  const opened = data?.find((e) => e.id === openId) ?? null;
  const failed = status === 'error' ? <ErrorLine message={errorMessage ?? s.sharedLoadError} retryLabel={t.common.retry} onRetry={() => void refresh()} /> : null;
  const loading = <p role="status" className="text-xs text-muted-foreground">{t.files.loading}</p>;

  if (openId) return opened ? <SharedViewer entry={opened} onBack={() => onOpen(null)} /> : (failed ?? loading);

  return (
    <div className="space-y-2">
      <Button asChild variant="ghost" size="sm">
        <Link to="/files"><ArrowLeft className="size-4" aria-hidden /> {s.backToFiles}</Link>
      </Button>
      {failed ??
        (!data ? (
          loading
        ) : data.length === 0 ? (
          <EmptyState title={s.sharedEmptyTitle} description={s.sharedEmptyBody} />
        ) : (
          <ul aria-label={s.sharedListLabel} className="flex flex-col gap-1">
            {data.map((e) => (
              <li key={e.id} className="flex items-center justify-between gap-2 rounded-lg px-3 py-1 hover:bg-accent/50">
                <button
                  type="button"
                  onClick={() => onOpen(e.id)}
                  className="min-w-0 flex-1 rounded-sm py-1 text-left text-sm outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
                >
                  <span className="block truncate">{e.name}</span>
                  <span className="block text-[11px] text-muted-foreground/80">{s.owner} {e.ownerName}</span>
                  <AuthorLine createdBy={e.createdBy} modifiedBy={e.modifiedBy} updatedAt={e.updatedAt} />
                </button>
                <span className="shrink-0 rounded-full border px-2 text-xs">{permLabel[e.perm]}</span>
              </li>
            ))}
          </ul>
        ))}
    </div>
  );
}

function SharedViewer({ entry, onBack }: { entry: SharedEntry; onBack: () => void }) {
  const t = useT();
  const s = t.files.share;
  const canWrite = entry.perm !== 'r';
  const [body, setBody] = useState<string | null>(null);
  const [savedBody, setSavedBody] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const getDoc = useRef<() => string>(() => '');
  const dirty = body !== null && body !== savedBody;
  useUnsavedGuard(dirty);

  useEffect(() => {
    if (entry.kind !== 'md') return;
    let live = true;
    getSharedContent(entry.id)
      .then((text) => {
        if (!live) return;
        setBody(text);
        setSavedBody(text);
      })
      .catch((e: unknown) => live && setError(fileErrorMessage(e, t, t.files.viewerError)));
    return () => {
      live = false;
    };
  }, [entry.id, entry.kind, t]);

  const onSave = async () => {
    const text = getDoc.current();
    try {
      await saveSharedContent(entry.id, text);
      setSavedBody(text);
      setError(null);
      setSaved(true);
    } catch (e) {
      setError(fileErrorMessage(e, t, t.files.saveError));
    }
  };

  return (
    <div className="space-y-2">
      <Button variant="ghost" size="sm" onClick={onBack}>
        <ArrowLeft className="size-4" aria-hidden /> {s.backToShared}
      </Button>
      <h2 className="text-sm font-medium">{entry.name}</h2>
      {entry.kind !== 'md' ? (
        <Notice role="status">{s.mdOnly}</Notice>
      ) : error && body === null ? (
        <Notice>{error}</Notice>
      ) : body === null ? (
        <p role="status" className="text-xs text-muted-foreground">{t.files.loading}</p>
      ) : canWrite ? (
        <>
          <MarkdownEditor
            initial={body}
            ariaLabel={t.files.editorLabel}
            slashLabels={t.files.slash}
            mermaidError={t.files.mermaidError}
            onReady={(g) => (getDoc.current = g)}
            onSave={() => void onSave()}
            onImage={() => Promise.resolve(null)} // no image upload through a shared file
            onChange={(doc) => {
              setBody(doc);
              setSaved(false);
            }}
          />
          {error ? <Notice>{error}</Notice> : null}
          <div className="flex items-center justify-end gap-2">
            <span role="status" aria-live="polite" className="text-[11px] text-muted-foreground/70">
              {dirty ? t.files.unsaved : saved ? t.files.saved : ''}
            </span>
            <Button size="sm" disabled={!dirty} onClick={() => void onSave()}>{s.save}</Button>
          </div>
        </>
      ) : (
        <div className="mx-auto max-w-[800px]">
          <Notice role="status">{s.readOnly}</Notice>
          <MarkdownView content={body} />
        </div>
      )}
    </div>
  );
}
