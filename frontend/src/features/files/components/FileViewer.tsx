import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { ErrorLine, Notice } from '@/components/ui/page-kit';
import { MarkdownView } from '@/components/ui/MarkdownView';
import { useT } from '@/lib/i18n';
import { downloadFile, getBlob, getContent, getFile, getText, saveContent, type FileRead } from '../api';
import { fileErrorMessage } from '../errors';
import { MarkdownEditor } from './MarkdownEditor';

type Save = 'idle' | 'saving' | 'saved' | 'error';

export function FileViewer({ entryId }: { entryId: string }) {
  const t = useT();
  const [entry, setEntry] = useState<FileRead | null>(null);
  const [body, setBody] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [save, setSave] = useState<Save>('idle');
  const [reload, setReload] = useState(0);
  const [reading, setReading] = useState(false);
  const [pdfUrl, setPdfUrl] = useState<string | null>(null);
  const getDoc = useRef<() => string>(() => '');
  const timer = useRef<number | undefined>(undefined);

  useEffect(() => {
    let live = true;
    setEntry(null);
    setBody(null);
    setError(null);
    setSave('idle');
    setReading(false);
    setPdfUrl(null);
    let url: string | null = null;
    (async () => {
      const file = await getFile(entryId);
      const text = file.kind === 'md' ? await getContent(file.id) : await getText(file.id);
      if (file.kind === 'pdf') {
        url = URL.createObjectURL(await getBlob(file.id));
        if (!live) URL.revokeObjectURL(url);
      }
      if (live) {
        setEntry(file);
        setBody(text);
        setPdfUrl(url);
      }
    })().catch((e: unknown) => live && setError(fileErrorMessage(e, t, t.files.viewerError)));
    return () => {
      live = false;
      window.clearTimeout(timer.current);
      if (url) URL.revokeObjectURL(url);
    };
  }, [entryId, t, reload]);

  const backTo = entry?.parentId ? `/files?folder=${entry.parentId}` : '/files';

  const onSave = async () => {
    if (!entry) return;
    window.clearTimeout(timer.current);
    setSave('saving');
    try {
      await saveContent(entry.id, getDoc.current());
      setError(null);
      setSave('saved');
    } catch (e) {
      setError(fileErrorMessage(e, t, t.files.saveError));
      setSave('error');
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Button asChild variant="ghost" size="sm">
          <Link to={backTo}>{t.files.back}</Link>
        </Button>
        {entry ? (
          <Button
            variant="outline"
            size="sm"
            onClick={() => void downloadFile(entry).catch((e: unknown) => setError(fileErrorMessage(e, t, t.files.actionError)))}
          >
            {t.files.download}
          </Button>
        ) : null}
      </div>
      {error && save !== 'error' ? (
        <ErrorLine message={error} retryLabel={t.common.retry} onRetry={() => setReload((n) => n + 1)} />
      ) : entry === null || body === null ? (
        <p role="status" className="text-xs text-muted-foreground/70">{t.files.loading}</p>
      ) : entry.kind === 'md' ? (
        <div className="space-y-2">
          <h2 className="text-sm font-medium">{entry.name}</h2>
          <div role="group" className="flex gap-1">
            {([false, true] as const).map((r) => (
              <Button key={String(r)} size="sm" variant={reading === r ? 'secondary' : 'ghost'} aria-pressed={reading === r} onClick={() => setReading(r)}>
                {r ? t.files.modeRead : t.files.modeEdit}
              </Button>
            ))}
          </div>
          {reading ? (
            <div className="rounded-xl border bg-card p-4">
              <MarkdownView content={body} />
            </div>
          ) : (
            <MarkdownEditor
              initial={body}
              ariaLabel={t.files.editorLabel}
              slashLabels={t.files.slash}
              onReady={(g) => (getDoc.current = g)}
              onSave={() => void onSave()}
              onChange={(doc) => {
                setBody(doc);
                setSave('idle');
                window.clearTimeout(timer.current);
                timer.current = window.setTimeout(() => void onSave(), 1500);
              }}
            />
          )}
          <div className="flex items-center gap-3">
            <Button size="sm" disabled={save === 'saving'} onClick={() => void onSave()}>
              {save === 'saving' ? t.files.saving : t.files.save}
            </Button>
            <span role="status" aria-live="polite" className="text-xs text-muted-foreground">
              {save === 'saving' ? t.files.saving : save === 'saved' ? t.files.saved : ''}
            </span>
            {save === 'error' && error ? <Notice>{error}</Notice> : null}
          </div>
        </div>
      ) : (
        <div className="space-y-2">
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
    </div>
  );
}
