import { ArrowLeft, Download, Eye, ImageOff, Image as ImageIcon, Pencil } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { PdfPages } from './PdfPages';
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
import { useUnsavedGuard } from '../useUnsavedGuard';
import { MarkdownEditor } from './MarkdownEditor';
import { TagEditor } from './TagEditor';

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
  const [showText, setShowText] = useState(false);
  const [hideImages, setHideImages] = useState(() => {
    try {
      return localStorage.getItem('files.hideImages') === '1';
    } catch {
      return false;
    }
  });
  const toggleImages = () =>
    setHideImages((h) => {
      try {
        localStorage.setItem('files.hideImages', h ? '0' : '1');
      } catch {
        // Not remembered when storage is blocked.
      }
      return !h;
    });
  const getDoc = useRef<() => string>(() => '');

  const dirty = body !== null && body !== savedBody;

  useUnsavedGuard(dirty);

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
    setShowText(false);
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
            {entry.kind === 'md' && !reading ? (
              <Button
                variant="ghost"
                size="icon"
                aria-label={hideImages ? t.files.showImages : t.files.hideImages}
                title={hideImages ? t.files.showImages : t.files.hideImages}
                aria-pressed={hideImages}
                onClick={toggleImages}
              >
                {hideImages ? <ImageIcon className="size-4" /> : <ImageOff className="size-4" />}
              </Button>
            ) : null}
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
          {entry.kind === 'md' || entry.kind === 'pdf' ? (
            <TagEditor
              entryId={entry.id}
              tags={entry.tags}
              folderNames={entry.relPath.split('/').slice(0, -1)}
              onChange={(tags) => setEntry({ ...entry, tags })}
            />
          ) : null}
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
                  hideImages={hideImages}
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
            <div className="mx-auto w-full max-w-5xl space-y-2">
              {body.trim() !== '' ? (
                <div role="group" aria-label={entry.name} className="flex gap-1.5">
                  {([false, true] as const).map((text) => (
                    <Button key={String(text)} size="sm" variant={showText === text ? 'default' : 'outline'} aria-pressed={showText === text} onClick={() => setShowText(text)}>
                      {text ? t.files.textHeading : t.files.viewOriginal}
                    </Button>
                  ))}
                </div>
              ) : null}
              {!showText && pdfUrl ? <PdfPages url={pdfUrl} label={t.files.pdfLabel} failed={t.files.viewerError} /> : null}
              {showText || body.trim() === '' ? (
                body.trim() === '' ? (
                  <p className="text-xs text-muted-foreground">{t.files.textEmpty}</p>
                ) : (
                  <div className="mx-auto min-h-[calc(100vh-9rem)] max-w-[800px]">
                    <MarkdownView content={body} />
                  </div>
                )
              ) : null}
            </div>
          )}
        </>
      )}
    </div>
  );
}
