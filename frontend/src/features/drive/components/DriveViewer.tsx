import { ArrowLeft } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { MarkdownView } from '@/components/ui/MarkdownView';
import { ErrorLine, Notice } from '@/components/ui/page-kit';
import { MarkdownEditor } from '@/features/files/components/MarkdownEditor';
import { useUnsavedGuard } from '@/features/files/useUnsavedGuard';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { isSafeDriveUrl } from '@/lib/searchApi';
import { getDriveBlob, getDriveFile, getDriveText, saveDriveText, type DriveFileMeta } from '../api';
import { useDriveTitle } from './DrivePage';

type Save = 'idle' | 'saving' | 'saved' | 'error';

export function DriveViewer({ entryId }: { entryId: string }) {
  const t = useT();
  const d = t.driveBrowser;
  const [meta, setMeta] = useState<DriveFileMeta | null>(null);
  const [body, setBody] = useState<string | null>(null);
  const [savedBody, setSavedBody] = useState<string | null>(null);
  const [version, setVersion] = useState('');
  const [textEditable, setTextEditable] = useState(false);
  const [blobUrl, setBlobUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [conflict, setConflict] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [save, setSave] = useState<Save>('idle');
  const [reload, setReload] = useState(0);
  const getDoc = useRef<() => string>(() => '');

  const dirty = body !== null && body !== savedBody;
  useUnsavedGuard(dirty);
  useDriveTitle(meta ? [...meta.path, { id: null, name: meta.entry.name }] : null);

  useEffect(() => {
    let live = true;
    let url: string | null = null;
    setMeta(null);
    setBody(null);
    setSavedBody(null);
    setBlobUrl(null);
    setError(null);
    setConflict(false);
    setNotice(null);
    setSave('idle');
    (async () => {
      const m = await getDriveFile(entryId);
      const kind = m.entry.kind;
      if (kind === 'markdown' || kind === 'text' || kind === 'doc') {
        const text = await getDriveText(entryId);
        if (!live) return;
        setBody(text.text);
        setSavedBody(text.text);
        setVersion(text.version);
        setTextEditable(text.canEdit && m.entry.canEdit && kind !== 'doc');
      } else if (kind === 'pdf' || kind === 'image') {
        url = URL.createObjectURL(await getDriveBlob(entryId));
        if (!live) {
          URL.revokeObjectURL(url);
          return;
        }
        setBlobUrl(url);
      }
      if (live) setMeta(m);
    })().catch((e: unknown) => live && setError(mapDomainErrorMessage(e, t, d.loadError)));
    return () => {
      live = false;
      if (url) URL.revokeObjectURL(url);
    };
  }, [entryId, t, d.loadError, reload]);

  const onSave = async () => {
    const text = getDoc.current();
    setSave('saving');
    try {
      const res = await saveDriveText(entryId, text, version);
      setVersion(res.version);
      setSavedBody(text);
      setError(null);
      setConflict(false);
      setSave('saved');
    } catch (e) {
      setConflict(e instanceof ApiError && e.code === 'drive_file_changed');
      setError(mapDomainErrorMessage(e, t, t.files.saveError));
      setSave('error');
    }
  };

  const status = save === 'saving' ? t.files.saving : dirty ? t.files.unsaved : save === 'saved' ? t.files.saved : '';

  if (error && save !== 'error') return <ErrorLine message={error} retryLabel={t.common.retry} onRetry={() => setReload((n) => n + 1)} />;
  if (meta === null) return <p role="status" className="text-xs text-muted-foreground/70">{d.loading}</p>;

  const { entry } = meta;
  const parent = meta.path[meta.path.length - 1];
  const url = isSafeDriveUrl(entry.webUrl) ? entry.webUrl : null;
  const editor = textEditable && body !== null;

  return (
    <div className="relative space-y-2">
      <div className="flex items-center justify-between gap-1">
        <Button asChild variant="ghost" size="icon">
          <Link to={parent ? `/drive?folder=${encodeURIComponent(parent.id)}` : '/drive'} aria-label={d.backToList} title={d.backToList}>
            <ArrowLeft className="size-4" />
          </Link>
        </Button>
        {url ? (
          <a href={url} target="_blank" rel="noopener noreferrer" className="text-xs text-muted-foreground underline-offset-2 hover:text-foreground hover:underline">
            {entry.kind === 'doc' ? d.openInDocs : d.openInDrive}
          </a>
        ) : null}
      </div>

      {editor ? (
        <MarkdownEditor
          initial={body}
          ariaLabel={t.files.editorLabel}
          slashLabels={t.files.slash}
          mermaidError={t.files.mermaidError}
          onReady={(g) => (getDoc.current = g)}
          onSave={() => void onSave()}
          onImage={async () => {
            setNotice(d.noImagePaste);
            return null;
          }}
          onChange={(doc) => {
            setBody(doc);
            setSave('idle');
          }}
        />
      ) : body !== null ? (
        <div className="mx-auto max-w-[800px] space-y-2">
          <p className="text-xs text-muted-foreground">{entry.kind === 'doc' ? d.docHint : d.readOnly}</p>
          {entry.kind === 'markdown' ? <MarkdownView content={body} /> : <pre className="whitespace-pre-wrap rounded-xl border bg-card p-4 text-sm">{body}</pre>}
        </div>
      ) : entry.kind === 'pdf' && blobUrl ? (
        <iframe title={t.files.pdfLabel} src={blobUrl} className="h-[36rem] w-full rounded-xl border bg-card" />
      ) : entry.kind === 'image' && blobUrl ? (
        <img src={blobUrl} alt={entry.name} className="mx-auto max-w-full rounded-xl" />
      ) : (
        <p className="py-10 text-center text-xs text-muted-foreground">{d.otherHint}</p>
      )}

      {notice ? <Notice>{notice}</Notice> : null}
      {save === 'error' && error ? (
        <Notice>
          {conflict ? d.changed : error}
          {conflict ? (
            <>
              {' '}
              <button type="button" className="underline-offset-2 hover:underline" onClick={() => setReload((n) => n + 1)}>{d.reload}</button>
            </>
          ) : null}
        </Notice>
      ) : null}
      {editor ? (
        <div className="pointer-events-none sticky bottom-2 flex justify-end">
          <span role="status" aria-live="polite" className="flex items-center gap-1 text-[11px] text-muted-foreground/70">
            {dirty && save !== 'saving' ? <span aria-hidden className="size-1.5 rounded-full bg-amber-400" /> : null}
            {status}
          </span>
        </div>
      ) : null}
    </div>
  );
}
