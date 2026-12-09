import { useCallback, useState, type FormEvent } from 'react';
import { ClipboardCheck, Loader2, Trash2 } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { listNotes } from '@/features/notes/api';
import { ApiError } from '@/lib/http';
import { getLocale, mapDomainErrorMessage, useLanguage, useT } from '@/lib/i18n';
import { useLabQuery } from '@/lib/useLabQuery';
import {
  createExam,
  deleteExam,
  examCreateInputSchema,
  listExams,
  type QuestionKind,
} from '../api';

export function ExamsListPage() {
  const t = useT();
  const { language } = useLanguage();
  const navigate = useNavigate();

  const examsQuery = useLabQuery(
    useCallback(() => listExams(50, 0), []),
    t.errors.forbidden,
    t.exams.loadError,
  );
  const notesQuery = useLabQuery(
    useCallback(() => listNotes(100, 0), []),
    t.errors.forbidden,
    t.exams.notesLoadError,
  );

  const [selectedNoteIds, setSelectedNoteIds] = useState<string[]>([]);
  const [questionCountInput, setQuestionCountInput] = useState('8');
  const [kinds, setKinds] = useState<QuestionKind[]>(['multiple_choice', 'open']);
  const [formError, setFormError] = useState<string | null>(null);
  const [aiNotConfigured, setAiNotConfigured] = useState(false);
  const [isCreating, setIsCreating] = useState(false);

  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const dateFormatter = new Intl.DateTimeFormat(getLocale(language), {
    dateStyle: 'medium',
    timeStyle: 'short',
  });

  const toggleNote = (noteId: string) => {
    setSelectedNoteIds((prev) => {
      if (prev.includes(noteId)) {
        return prev.filter((id) => id !== noteId);
      }
      if (prev.length >= 10) {
        return prev;
      }
      return [...prev, noteId];
    });
  };

  const toggleKind = (kind: QuestionKind) => {
    setKinds((prev) =>
      prev.includes(kind) ? prev.filter((item) => item !== kind) : [...prev, kind],
    );
  };

  const handleCreate = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setFormError(null);
    setAiNotConfigured(false);

    if (selectedNoteIds.length < 1 || selectedNoteIds.length > 10) {
      setFormError(t.exams.selectNoteError);
      return;
    }
    if (kinds.length < 1) {
      setFormError(t.exams.selectKindError);
      return;
    }

    const parsedCount = Number.parseInt(questionCountInput, 10);
    const parsed = examCreateInputSchema.safeParse({
      noteIds: selectedNoteIds,
      questionCount: Number.isFinite(parsedCount) ? parsedCount : 0,
      kinds,
    });
    if (!parsed.success) {
      setFormError(t.exams.createError);
      return;
    }

    setIsCreating(true);
    try {
      const created = await createExam(parsed.data);
      navigate(`/exams/${created.id}`);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      if (error instanceof ApiError && error.code === 'ai_not_configured') {
        setAiNotConfigured(true);
      } else {
        setFormError(mapDomainErrorMessage(error, t, t.exams.createError));
      }
    } finally {
      setIsCreating(false);
    }
  };

  const handleDelete = async (examId: string) => {
    setDeleteError(null);
    setIsDeleting(true);
    try {
      await deleteExam(examId);
      setConfirmDeleteId(null);
      await examsQuery.refresh();
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setDeleteError(mapDomainErrorMessage(error, t, t.exams.deleteError));
    } finally {
      setIsDeleting(false);
    }
  };

  const notes = notesQuery.data?.items ?? [];
  const exams = examsQuery.data?.items ?? [];

  return (
    <section aria-labelledby="exams-heading" className="space-y-6">
      <header className="space-y-1">
        <h1 id="exams-heading" className="text-xl font-semibold text-ink">
          {t.exams.heading}
        </h1>
        <p className="text-[13px] text-muted-foreground">{t.exams.subtitle}</p>
      </header>

      <form
        onSubmit={(event) => void handleCreate(event)}
        className="rounded-panel border border-border bg-surface p-5 space-y-4"
      >
        <h2 className="text-sm font-semibold text-ink">{t.exams.createHeading}</h2>

        <fieldset className="space-y-2">
          <legend className="text-[13px] font-medium text-ink">{t.exams.notesLabel}</legend>
          {notesQuery.status === 'loading' && notesQuery.data === null ? (
            <p role="status" className="text-[12.5px] text-muted-foreground">
              {t.notes.loading}
            </p>
          ) : notesQuery.status === 'error' ? (
            <p role="alert" className="text-[12.5px] text-danger">
              {notesQuery.errorMessage}
            </p>
          ) : notes.length === 0 ? (
            <p className="text-[12.5px] text-muted-foreground">{t.exams.notesEmpty}</p>
          ) : (
            <div className="grid max-h-48 grid-cols-1 gap-2 overflow-y-auto rounded-field border border-border bg-page p-3 sm:grid-cols-2">
              {notes.map((note) => {
                const checked = selectedNoteIds.includes(note.id);
                const disabled = !checked && selectedNoteIds.length >= 10;
                return (
                  <label
                    key={note.id}
                    className="flex cursor-pointer items-center gap-2 rounded-control px-2 py-1.5 text-[13px] text-ink hover:bg-surface"
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      disabled={disabled || isCreating}
                      onChange={() => toggleNote(note.id)}
                      className="h-4 w-4 rounded border-borderRaised bg-raised text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                    />
                    <span className="truncate">{note.title}</span>
                  </label>
                );
              })}
            </div>
          )}
        </fieldset>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <label htmlFor="exam-question-count" className="block text-[13px] font-medium text-ink">
              {t.exams.questionCountLabel}
            </label>
            <input
              id="exam-question-count"
              name="questionCount"
              type="number"
              min={1}
              max={20}
              value={questionCountInput}
              disabled={isCreating}
              onChange={(event) => {
                setQuestionCountInput(event.target.value);
              }}
              className="w-full rounded-control border border-borderRaised bg-raised px-3 py-2 text-[13px] text-ink tabular-nums focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            />
          </div>

          <fieldset className="space-y-1.5">
            <legend className="text-[13px] font-medium text-ink">{t.exams.kindsLabel}</legend>
            <div className="flex flex-wrap items-center gap-4 pt-1.5">
              <label className="flex cursor-pointer items-center gap-2 text-[13px] text-ink">
                <input
                  type="checkbox"
                  checked={kinds.includes('multiple_choice')}
                  disabled={isCreating}
                  onChange={() => toggleKind('multiple_choice')}
                  className="h-4 w-4 rounded border-borderRaised bg-raised text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                />
                <span>{t.exams.kindMultipleChoice}</span>
              </label>
              <label className="flex cursor-pointer items-center gap-2 text-[13px] text-ink">
                <input
                  type="checkbox"
                  checked={kinds.includes('open')}
                  disabled={isCreating}
                  onChange={() => toggleKind('open')}
                  className="h-4 w-4 rounded border-borderRaised bg-raised text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                />
                <span>{t.exams.kindOpen}</span>
              </label>
            </div>
          </fieldset>
        </div>

        {aiNotConfigured ? (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-3 rounded-field border border-warn/40 bg-warn/10 px-4 py-3 text-[13px] text-ink"
          >
            <span>{t.exams.aiNotConfiguredPrefix}</span>
            <Link
              to="/settings"
              className="font-semibold text-foreground underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {t.exams.aiNotConfiguredLink}
            </Link>
          </div>
        ) : null}

        {formError ? (
          <p role="alert" className="text-[13px] text-danger">
            {formError}
          </p>
        ) : null}

        {isCreating ? (
          <p role="status" className="flex items-center gap-2 text-[13px] text-foreground">
            <Loader2 className="h-4 w-4 animate-spin motion-reduce:animate-none" aria-hidden="true" />
            <span>{t.exams.generatingStatus}</span>
          </p>
        ) : null}

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={isCreating || notes.length === 0}
            className="inline-flex items-center gap-2 rounded-control bg-primary px-4 py-2 text-[13px] font-semibold text-primary-foreground transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
          >
            {isCreating ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin motion-reduce:animate-none" aria-hidden="true" />
                <span>{t.exams.creatingButton}</span>
              </>
            ) : (
              <span>{t.exams.createButton}</span>
            )}
          </button>
        </div>
      </form>

      {deleteError ? (
        <p role="alert" className="text-[13px] text-danger">
          {deleteError}
        </p>
      ) : null}

      {examsQuery.status === 'error' ? (
        <div role="alert" className="rounded-panel border border-border bg-surface p-5 space-y-3">
          <p className="text-[13px] text-danger">{examsQuery.errorMessage}</p>
          <button
            type="button"
            onClick={() => void examsQuery.refresh()}
            className="rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-[13px] text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {t.common.retry}
          </button>
        </div>
      ) : examsQuery.status === 'loading' && examsQuery.data === null ? (
        <p role="status" className="text-[13px] text-muted-foreground">
          {t.exams.loading}
        </p>
      ) : exams.length === 0 ? (
        <div className="rounded-panel border border-border bg-surface p-8 text-center space-y-2">
          <ClipboardCheck className="mx-auto h-7 w-7 text-muted-foreground" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-ink">{t.exams.emptyTitle}</h2>
          <p className="text-[13px] text-muted-foreground">{t.exams.emptyDescription}</p>
        </div>
      ) : (
        <ul aria-label={t.exams.listLabel} className="space-y-2">
          {exams.map((exam) => {
            const isSubmitted = exam.submittedAt !== null;
            const scorePercent = exam.score !== null ? `${Math.round(exam.score * 100)}%` : null;
            return (
              <li
                key={exam.id}
                className="flex flex-wrap items-center justify-between gap-4 rounded-field border border-border bg-surface px-4 py-3"
              >
                <div className="min-w-0 space-y-1">
                  <Link
                    to={`/exams/${exam.id}`}
                    className="block truncate text-sm font-medium text-ink hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    {exam.title}
                  </Link>
                  <div className="flex flex-wrap items-center gap-3 text-[12px] text-muted-foreground tabular-nums">
                    <span>
                      {t.exams.createdLabel}: {dateFormatter.format(new Date(exam.createdAt))}
                    </span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                        isSubmitted ? 'bg-ok/15 text-ok' : 'bg-accent text-foreground'
                      }`}
                    >
                      {isSubmitted ? t.exams.statusSubmitted : t.exams.statusPending}
                    </span>
                    {scorePercent !== null ? (
                      <span className="font-mono font-semibold text-ink">
                        {t.exams.scoreLabel}: {scorePercent}
                      </span>
                    ) : null}
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <Link
                    to={`/exams/${exam.id}`}
                    className="rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-[12.5px] font-medium text-ink transition-colors hover:border-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    {isSubmitted ? t.exams.reviewExam : t.exams.openExam}
                  </Link>
                  {confirmDeleteId === exam.id ? (
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={isDeleting}
                        onClick={() => void handleDelete(exam.id)}
                        className="rounded-control bg-danger px-2.5 py-1.5 text-[12px] font-semibold text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      >
                        {t.exams.confirmDelete}
                      </button>
                      <button
                        type="button"
                        disabled={isDeleting}
                        onClick={() => setConfirmDeleteId(null)}
                        className="rounded-control border border-borderRaised bg-raised px-2.5 py-1.5 text-[12px] text-muted-foreground hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      >
                        {t.exams.cancelDelete}
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      aria-label={`${t.exams.deleteExam} ${exam.title}`}
                      onClick={() => setConfirmDeleteId(exam.id)}
                      className="rounded-control p-1.5 text-muted-foreground hover:text-danger focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                    </button>
                  )}
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
