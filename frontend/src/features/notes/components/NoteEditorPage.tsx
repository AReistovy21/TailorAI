import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { ArrowLeft, CheckCircle2, Save, Trash2 } from 'lucide-react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { MarkdownView } from '@/components/ui/MarkdownView';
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
      <p role="status" className="text-[13px] text-muted-foreground">
        {t.notes.loading}
      </p>
    );
  }

  if (loadState === 'not_found') {
    return (
      <div className="rounded-panel border border-border bg-surface p-6 space-y-3">
        <h1 className="text-lg font-semibold text-ink">{t.notes.editor.notFoundTitle}</h1>
        <p className="text-[13px] text-muted-foreground">{t.notes.editor.notFoundDescription}</p>
        <Link
          to="/notes"
          className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-[13px] font-medium text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          <span>{t.notes.editor.backToList}</span>
        </Link>
      </div>
    );
  }

  if (loadState === 'error') {
    return (
      <div role="alert" className="rounded-panel border border-border bg-surface p-6 space-y-3">
        <p className="text-[13px] text-danger">{loadError}</p>
        <button
          type="button"
          onClick={() => void loadNote()}
          className="rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-[13px] text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {t.common.retry}
        </button>
      </div>
    );
  }

  return (
    <section aria-labelledby="note-editor-heading" className="space-y-5">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <Link
            to="/notes"
            className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-2.5 py-1.5 text-[12.5px] font-medium text-ink transition-colors hover:border-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.notes.editor.backToList}</span>
          </Link>
          <h1 id="note-editor-heading" className="text-xl font-semibold text-ink">
            {isNew ? t.notes.editor.newHeading : t.notes.editor.editHeading}
          </h1>
          {note ? <SourceKindBadge sourceKind={note.sourceKind} /> : null}
          {note?.sourceRef ? (
            <span className="rounded-full border border-border bg-elevated px-2.5 py-0.5 font-mono text-[11px] text-muted-foreground">
              {note.sourceRef}
            </span>
          ) : null}
        </div>

        {!isNew ? (
          <button
            type="button"
            disabled={isDeleting}
            onClick={() => setConfirmDeleteOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-[12.5px] font-medium text-danger transition-colors hover:border-danger/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
          >
            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.notes.editor.deleteButton}</span>
          </button>
        ) : null}
      </header>

      {confirmDeleteOpen ? (
        <div
          role="alertdialog"
          aria-labelledby="confirm-delete-title"
          className="rounded-panel border border-danger/50 bg-surface p-4 space-y-3"
        >
          <div className="space-y-1">
            <h2 id="confirm-delete-title" className="text-sm font-semibold text-ink">
              {t.notes.editor.confirmDeleteTitle}
            </h2>
            <p className="text-[13px] text-muted-foreground">{t.notes.editor.confirmDeleteBody}</p>
          </div>
          {deleteError ? (
            <p role="alert" className="text-[12.5px] text-danger">
              {deleteError}
            </p>
          ) : null}
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={isDeleting}
              onClick={() => void handleDelete()}
              className="rounded-control bg-danger px-3 py-1.5 text-[12.5px] font-semibold text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
            >
              {isDeleting ? t.notes.editor.deletingButton : t.notes.editor.confirmDeleteAction}
            </button>
            <button
              type="button"
              disabled={isDeleting}
              onClick={() => setConfirmDeleteOpen(false)}
              className="rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-[12.5px] font-medium text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {t.common.cancel}
            </button>
          </div>
        </div>
      ) : null}

      <form onSubmit={(e) => void handleSave(e)} className="space-y-4" noValidate>
        <div className="rounded-panel border border-border bg-surface p-5 space-y-4">
          <div>
            <label htmlFor="note-title" className="block text-xs font-medium text-muted-foreground mb-1">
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
              className="w-full rounded-control border border-borderRaised bg-elevated px-3 py-2 text-sm font-medium text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="flex flex-col">
              <label htmlFor="note-body" className="block text-xs font-medium text-muted-foreground mb-1">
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
                className="min-h-[320px] w-full flex-1 resize-y rounded-control border border-borderRaised bg-elevated p-3 font-mono text-[13px] leading-relaxed text-ink placeholder:font-sans placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              />
            </div>

            <div className="flex flex-col">
              <span className="block text-xs font-medium text-muted-foreground mb-1">
                {t.notes.editor.previewHeading}
              </span>
              <div className="min-h-[320px] flex-1 rounded-control border border-border bg-elevated p-4">
                <MarkdownView content={body} emptyText={t.notes.editor.previewEmpty} />
              </div>
            </div>
          </div>
        </div>

        {saveError ? (
          <p role="alert" className="text-[13px] text-danger">
            {saveError}
          </p>
        ) : null}

        {savedNotice ? (
          <p
            role="status"
            aria-live="polite"
            className="inline-flex items-center gap-1.5 text-[13px] text-ok"
          >
            <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            <span>{t.notes.editor.savedBanner}</span>
          </p>
        ) : null}

        <div className="flex items-center gap-3">
          <button
            type="submit"
            disabled={isSaving}
            className="inline-flex items-center gap-1.5 rounded-control bg-primary px-4 py-2 text-[13px] font-semibold text-primary-foreground transition-colors hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
          >
            <Save className="h-4 w-4" aria-hidden="true" />
            <span>{isSaving ? t.notes.editor.savingButton : t.notes.editor.saveButton}</span>
          </button>
        </div>
      </form>
    </section>
  );
}
