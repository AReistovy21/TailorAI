// Editor chrome in the look of LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness): lh-input fields, lh-prose preview, delete-source-dialog frame; see NOTICE.md.
import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { MarkdownView } from '@/components/ui/MarkdownView';
import { ConfirmDeleteDialog, ErrorLine, EYEBROW, Notice } from '@/components/ui/page-kit';
import { StatusBadge } from '@/components/ui/status-badge';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import {
  createNote,
  deleteNote,
  getNote,
  noteCreateInputSchema,
  updateNote,
  type NoteRead,
} from '../api';
import { SourceKindBadge } from './SourceKindBadge';

export function NoteEditorPage() {
  const { id } = useParams<{ id: string }>();
  const isNew = id === 'new';
  const navigate = useNavigate();
  const t = useT();

  const [note, setNote] = useState<NoteRead | null>(null);
  const [title, setTitle] = useState('');
  const [body, setBody] = useState('');
  const [loadState, setLoadState] = useState<'loading' | 'ready' | 'not_found' | 'error'>(
    isNew ? 'ready' : 'loading',
  );
  const [loadError, setLoadError] = useState<string | null>(null);

  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [savedNotice, setSavedNotice] = useState(false);

  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const loadNote = useCallback(async () => {
    if (!id || id === 'new') {
      setNote(null);
      setTitle('');
      setBody('');
      setLoadState('ready');
      return;
    }
    setLoadState('loading');
    setLoadError(null);
    try {
      const fetched = await getNote(id);
      setNote(fetched);
      setTitle(fetched.title);
      setBody(fetched.body);
      setLoadState('ready');
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      if (error instanceof ApiError && error.status === 404) {
        setLoadState('not_found');
        return;
      }
      setLoadError(mapDomainErrorMessage(error, t, t.notes.loadError));
      setLoadState('error');
    }
  }, [id, navigate, t]);

  useEffect(() => {
    void loadNote();
  }, [loadNote]);

  const handleSave = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSaveError(null);
    setSavedNotice(false);

    const parsed = noteCreateInputSchema.safeParse({ title, body });
    if (!parsed.success) {
      setSaveError(t.notes.editor.titleRequiredError);
      return;
    }

    setIsSaving(true);
    try {
      if (isNew) {
        const created = await createNote(parsed.data);
        navigate(`/notes/${created.id}`, { replace: true });
        return;
      }
      if (id) {
        const updated = await updateNote(id, parsed.data);
        setNote(updated);
        setTitle(updated.title);
        setBody(updated.body);
        setSavedNotice(true);
      }
    } catch (error) {
      setSaveError(mapDomainErrorMessage(error, t, t.notes.editor.saveError));
    } finally {
      setIsSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!id || isNew) return;
    setDeleteError(null);
    setIsDeleting(true);
    try {
      await deleteNote(id);
      navigate('/notes', { replace: true });
    } catch (error) {
      setDeleteError(mapDomainErrorMessage(error, t, t.notes.editor.deleteError));
    } finally {
      setIsDeleting(false);
    }
  };

  if (loadState === 'loading') {
    return (
      <p role="status" className="text-xs text-muted-foreground/70">
        {t.notes.loading}
      </p>
    );
  }

  if (loadState === 'not_found') {
    return (
      <div className="mx-auto max-w-3xl space-y-3">
        <h1 className="font-title text-2xl">{t.notes.editor.notFoundTitle}</h1>
        <p className="text-xs text-muted-foreground">{t.notes.editor.notFoundDescription}</p>
        <Button asChild variant="outline" size="sm">
          <Link to="/notes">{t.notes.editor.backToList}</Link>
        </Button>
      </div>
    );
  }

  if (loadState === 'error') {
    return <ErrorLine message={loadError ?? ''} retryLabel={t.common.retry} onRetry={() => void loadNote()} />;
  }

  return (
    <section aria-labelledby="note-editor-heading" className="mx-auto max-w-6xl space-y-5">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <Button asChild variant="ghost" size="sm">
            <Link to="/notes">← {t.notes.editor.backToList}</Link>
          </Button>
          <h1 id="note-editor-heading" className="font-title text-2xl">
            {isNew ? t.notes.editor.newHeading : t.notes.editor.editHeading}
          </h1>
          {note ? <SourceKindBadge sourceKind={note.sourceKind} /> : null}
          {note?.sourceRef ? <StatusBadge text={note.sourceRef} /> : null}
        </div>

        {!isNew ? (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            disabled={isDeleting}
            onClick={() => setConfirmDeleteOpen(true)}
            className="text-destructive hover:text-destructive"
          >
            {t.notes.editor.deleteButton}
          </Button>
        ) : null}
      </header>

      {confirmDeleteOpen ? (
        <ConfirmDeleteDialog
          title={t.notes.editor.confirmDeleteTitle}
          body={t.notes.editor.confirmDeleteBody}
          confirmLabel={isDeleting ? t.notes.editor.deletingButton : t.notes.editor.confirmDeleteAction}
          cancelLabel={t.common.cancel}
          busy={isDeleting}
          failure={deleteError}
          onConfirm={() => void handleDelete()}
          onClose={() => setConfirmDeleteOpen(false)}
        />
      ) : null}

      <form onSubmit={(e) => void handleSave(e)} className="space-y-4" noValidate>
        <div>
          <label htmlFor="note-title" className={`mb-1 block ${EYEBROW}`}>
            {t.notes.editor.titleLabel}
          </label>
          <input
            id="note-title"
            name="title"
            type="text"
            autoComplete="off"
            value={title}
            onChange={(e) => {
              setTitle(e.target.value);
              setSavedNotice(false);
              setSaveError(null);
            }}
            placeholder={t.notes.editor.titlePlaceholder}
            className="lh-input w-full rounded-lg border bg-background px-2 py-1.5 text-foreground outline-none placeholder:text-muted-foreground focus:ring-1 focus:ring-ring"
          />
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="flex flex-col">
            <label htmlFor="note-body" className={`mb-1 block ${EYEBROW}`}>
              {t.notes.editor.bodyLabel}
            </label>
            <textarea
              id="note-body"
              name="body"
              rows={16}
              value={body}
              onChange={(e) => {
                setBody(e.target.value);
                setSavedNotice(false);
              }}
              placeholder={t.notes.editor.bodyPlaceholder}
              className="lh-input min-h-[320px] w-full flex-1 resize-y rounded-lg border bg-background p-3 font-mono text-sm text-foreground outline-none placeholder:text-muted-foreground focus:ring-1 focus:ring-ring"
            />
          </div>

          <div className="flex flex-col">
            <span className={`mb-1 block ${EYEBROW}`}>{t.notes.editor.previewHeading}</span>
            <div className="min-h-[320px] flex-1 rounded-xl border bg-card p-4">
              <MarkdownView content={body} emptyText={t.notes.editor.previewEmpty} />
            </div>
          </div>
        </div>

        {saveError ? <Notice>{saveError}</Notice> : null}
        {savedNotice ? <Notice role="status">{t.notes.editor.savedBanner}</Notice> : null}

        <div className="flex items-center gap-3">
          <Button type="submit" size="sm" disabled={isSaving}>
            {isSaving ? t.notes.editor.savingButton : t.notes.editor.saveButton}
          </Button>
        </div>
      </form>
    </section>
  );
}
