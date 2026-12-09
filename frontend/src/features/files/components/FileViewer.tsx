import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { ErrorLine, Notice } from '@/components/ui/page-kit';
import { Textarea } from '@/components/ui/textarea';
import { useT } from '@/lib/i18n';
import { downloadFile, getContent, getFile, getText, saveContent, type FileRead } from '../api';
import { fileErrorMessage } from '../errors';

type Save = 'idle' | 'saving' | 'saved' | 'error';

export function FileViewer({ entryId }: { entryId: string }) {
  const t = useT();
  const [entry, setEntry] = useState<FileRead | null>(null);
  const [body, setBody] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [save, setSave] = useState<Save>('idle');
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let live = true;
    setEntry(null);
    setBody(null);
    setError(null);
    setSave('idle');
    (async () => {
      const file = await getFile(entryId);
      const text = file.kind === 'md' ? await getContent(file.id) : await getText(file.id);
      if (live) {
        setEntry(file);
        setBody(text);
      }
    })().catch((e: unknown) => live && setError(fileErrorMessage(e, t, t.files.viewerError)));
    return () => {
      live = false;
    };
  }, [entryId, t, reload]);

  const backTo = entry?.parentId ? `/files?folder=${entry.parentId}` : '/files';

  const onSave = async () => {
    if (!entry || body === null) return;
    setSave('saving');
    try {
      await saveContent(entry.id, body);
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
          <Textarea
            aria-label={t.files.editorLabel}
            value={body}
            onChange={(e) => {
              setBody(e.target.value);
              setSave('idle');
            }}
            className="min-h-80 font-mono text-sm"
          />
          <div className="flex items-center gap-3">
            <Button size="sm" disabled={save === 'saving'} onClick={() => void onSave()}>
              {save === 'saving' ? t.files.saving : t.files.save}
            </Button>
            {save === 'saved' ? <Notice role="status">{t.files.saved}</Notice> : null}
            {save === 'error' && error ? <Notice>{error}</Notice> : null}
          </div>
        </div>
      ) : (
        <div className="space-y-2">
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
