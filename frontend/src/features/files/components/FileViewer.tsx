import { ArrowLeft, Download, Eye, Pencil } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { ErrorLine, Notice } from '@/components/ui/page-kit';
import { MarkdownView } from '@/components/ui/MarkdownView';
import { useT } from '@/lib/i18n';
import {
  downloadFile,
  getBlob,
  getContent,
  getFile,
  getText,
  inlineImageUrl,
  saveContent,
  uploadImage,
  type FileRead,
} from '../api';
import { pastedImageName } from '../editor/syntax';
import { fileErrorMessage } from '../errors';
import { MarkdownEditor } from './MarkdownEditor';

type Save = 'idle' | 'saving' | 'saved' | 'error';

export function FileViewer({ entryId }: { entryId: string }) {
  const t = useT();
  const [entry, setEntry] = useState<FileRead | null>(null);
  const [body, setBody] = useState<string | null>(null);
  const [savedBody, setSavedBody] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [imageError, setImageError] = useState<string | null>(null);
  const [save, setSave] = useState<Save>('idle');
  const [reload, setReload] = useState(0);
  const [reading, setReading] = useState(false);
  const [pdfUrl, setPdfUrl] = useState<string | null>(null);
  const getDoc = useRef<() => string>(() => '');

  const dirty = body !== null && body !== savedBody;

  // Closing the tab or following a link inside the app with unsaved text asks first.
  useEffect(() => {
    if (!dirty) return;
    const beforeUnload = (e: BeforeUnloadEvent) => e.preventDefault();
    const onClick = (e: MouseEvent) => {
      const a = e.target instanceof Element ? e.target.closest('a[href]') : null;
      if (a && !a.getAttribute('href')?.startsWith('http') && !window.confirm(t.files.leaveConfirm)) {
        e.preventDefault();
        e.stopPropagation();
      }
    };
    window.addEventListener('beforeunload', beforeUnload);
    document.addEventListener('click', onClick, true);
    return () => {
      window.removeEventListener('beforeunload', beforeUnload);
      document.removeEventListener('click', onClick, true);
    };
  }, [dirty, t]);

  useEffect(() => {
    let live = true;
    setEntry(null);
    setBody(null);
    setSavedBody(null);
    setError(null);
    setImageError(null);
    setSave('idle');
    setReading(false);
    setPdfUrl(null);
    let url: string | null = null;
    (async () => {
      const file = await getFile(entryId);
      const text = file.kind === 'md' ? await getContent(file.id) : file.kind === 'image' ? '' : await getText(file.id);
      if (file.kind === 'pdf') {
        url = URL.createObjectURL(await getBlob(file.id));
        if (!live) URL.revokeObjectURL(url);
      }
      if (live) {
        setEntry(file);
        setBody(text);
        setSavedBody(text);
        setPdfUrl(url);
      }
    })().catch((e: unknown) => live && setError(fileErrorMessage(e, t, t.files.viewerError)));
    return () => {
      live = false;
      if (url) URL.revokeObjectURL(url);
    };
  }, [entryId, t, reload]);

  const onSave = async () => {
    if (!entry) return;
    const text = getDoc.current();
    setSave('saving');
    try {
      await saveContent(entry.id, text);
      setSavedBody(text);
      setError(null);
      setSave('saved');
    } catch (e) {
      setError(fileErrorMessage(e, t, t.files.saveError));
      setSave('error');
    }
  };

  const onImage = async (file: File): Promise<string | null> => {
    if (!entry) return null;
    try {
      const image = await uploadImage(entry.parentId, file, pastedImageName(new Date(), file.type));
      setImageError(null);
      return `![](${inlineImageUrl(image.id)})`;
    } catch (e) {
      setImageError(fileErrorMessage(e, t, t.files.imageUploadError));
      return null;
    }
  };

  const status = save === 'saving' ? t.files.saving : dirty ? t.files.unsaved : save === 'saved' ? t.files.saved : '';

  return (
    <div className="relative">
      {error && save !== 'error' ? (
        <ErrorLine message={error} retryLabel={t.common.retry} onRetry={() => setReload((n) => n + 1)} />
      ) : entry === null || body === null ? (
        <p role="status" className="text-xs text-muted-foreground/70">{t.files.loading}</p>
      ) : (
        <>
          <div className="mb-2 flex items-center justify-between gap-1">
            <Button asChild variant="ghost" size="icon">
              <Link
                to={entry.parentId ? `/files?folder=${entry.parentId}` : '/files'}
                aria-label={t.files.backToList}
                title={t.files.backToList}
              >
                <ArrowLeft className="size-4" />
              </Link>
            </Button>
            <div className="flex gap-1">
            {entry.kind === 'md' ? (
              <Button
                variant="ghost"
                size="icon"
                aria-label={reading ? t.files.modeEdit : t.files.modeRead}
                title={reading ? t.files.modeEdit : t.files.modeRead}
                onClick={() => setReading((r) => !r)}
              >
                {reading ? <Pencil className="size-4" /> : <Eye className="size-4" />}
              </Button>
            ) : null}
            <Button
              variant="ghost"
              size="icon"
              aria-label={t.files.download}
              title={t.files.download}
              onClick={() => void downloadFile(entry).catch((e: unknown) => setError(fileErrorMessage(e, t, t.files.actionError)))}
            >
              <Download className="size-4" />
            </Button>
            </div>
          </div>
          {entry.kind === 'md' ? (
            <>
              {reading ? (
                <div className="mx-auto min-h-[calc(100vh-9rem)] max-w-[800px]">
                  <MarkdownView content={body} />
                </div>
              ) : (
                <MarkdownEditor
                  initial={body}
                  ariaLabel={t.files.editorLabel}
                  slashLabels={t.files.slash}
                  mermaidError={t.files.mermaidError}
                  onReady={(g) => (getDoc.current = g)}
                  onSave={() => void onSave()}
                  onImage={onImage}
                  onChange={(doc) => {
                    setBody(doc);
                    setSave('idle');
                  }}
                />
              )}
              {imageError ? <Notice>{imageError}</Notice> : null}
              {save === 'error' && error ? <Notice>{error}</Notice> : null}
              <div className="pointer-events-none sticky bottom-2 flex justify-end">
                <span role="status" aria-live="polite" className="flex items-center gap-1 text-[11px] text-muted-foreground/70">
                  {dirty && save !== 'saving' ? <span aria-hidden className="size-1.5 rounded-full bg-amber-400" /> : null}
                  {status}
                </span>
              </div>
            </>
          ) : entry.kind === 'image' ? (
            <img src={inlineImageUrl(entry.id)} alt={entry.name} className="mx-auto max-w-full rounded-xl" />
          ) : (
            <div className="mx-auto max-w-3xl space-y-2">
              {pdfUrl ? <iframe title={t.files.pdfLabel} src={pdfUrl} className="h-[36rem] w-full rounded-xl border bg-card" /> : null}
              <h2 className="text-sm font-medium">
                {entry.name} · {t.files.textHeading}
              </h2>
              {body.trim() === '' ? (
                <p className="text-xs text-muted-foreground">{t.files.textEmpty}</p>
              ) : (
                <pre className="max-h-[32rem] overflow-auto whitespace-pre-wrap rounded-xl border bg-card p-4 text-sm">{body}</pre>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
