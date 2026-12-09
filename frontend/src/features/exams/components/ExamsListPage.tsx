// Form rows, lists and the delete dialog in the look of LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness): settings rows, question-dock option rows, delete-source-dialog; see NOTICE.md.
import { useCallback, useRef, useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { ConfirmDeleteDialog, EmptyState, ErrorLine, EYEBROW, Notice, PageHeader } from '@/components/ui/page-kit';
import { StatusBadge } from '@/components/ui/status-badge';
import { listNoteFiles } from '@/features/files/api';
import type { Area } from '@/features/study/api';
import { StudyDashboard } from '@/features/study/components/StudyDashboard';
import { ApiError } from '@/lib/http';
import { getLocale, mapDomainErrorMessage, useLanguage, useT } from '@/lib/i18n';
import { useLabQuery } from '@/lib/useLabQuery';
import { cn } from '@/lib/utils';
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
    useCallback(() => listNoteFiles(100), []),
    t.errors.forbidden,
    t.exams.notesLoadError,
  );

  const generateRef = useRef<HTMLFormElement>(null);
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

  // From an area block: preselect the notes inside that folder (at most 10) and jump to the form.
  const generateForArea = (area: Area) => {
    const inside = (notesQuery.data?.items ?? []).filter((n) => n.title.startsWith(`${area.path}/`));
    setSelectedNoteIds(inside.slice(0, 10).map((n) => n.id));
    generateRef.current?.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  };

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
  const optionRow = (checked: boolean) =>
    cn(
      'flex cursor-pointer items-center gap-3 rounded-lg border px-3 py-2 text-left text-sm transition-colors has-[:focus-visible]:border-ring',
      checked ? 'border-primary bg-accent' : 'hover:bg-accent/50',
    );
  const mark = (checked: boolean) => (
    <span
      aria-hidden
      className={cn(
        'flex size-4 shrink-0 items-center justify-center rounded-sm border',
        checked ? 'border-primary bg-primary text-primary-foreground' : 'border-muted-foreground/40',
      )}
    >
      {checked ? '✓' : ''}
    </span>
  );

  return (
    <section aria-labelledby="exams-heading" className="mx-auto max-w-6xl space-y-10">
      <PageHeader id="exams-heading" title={t.study.heading} subtitle={t.study.subtitle} />

      <StudyDashboard onGenerate={generateForArea} />

      <form ref={generateRef} onSubmit={(event) => void handleCreate(event)} className="mx-auto max-w-3xl scroll-mt-6 space-y-5">
        <h2 className="text-sm uppercase tracking-widest text-foreground">{t.study.generateHeading}</h2>

        <fieldset className="space-y-2">
          <legend className={cn('mb-2', EYEBROW)}>{t.exams.notesLabel}</legend>
          {notesQuery.status === 'loading' && notesQuery.data === null ? (
            <p role="status" className="text-xs text-muted-foreground/70">
              {t.notes.loading}
            </p>
          ) : notesQuery.status === 'error' ? (
            <Notice>{notesQuery.errorMessage}</Notice>
          ) : notes.length === 0 ? (
            <p className="text-xs text-muted-foreground">{t.exams.notesEmpty}</p>
          ) : (
            <div className="grid max-h-56 grid-cols-1 gap-2 overflow-y-auto sm:grid-cols-2">
              {notes.map((note) => {
                const checked = selectedNoteIds.includes(note.id);
                const disabled = !checked && selectedNoteIds.length >= 10;
                return (
                  <label key={note.id} className={cn(optionRow(checked), disabled && 'opacity-40')}>
                    <input
                      type="checkbox"
                      checked={checked}
                      disabled={disabled || isCreating}
                      onChange={() => toggleNote(note.id)}
                      className="sr-only"
                    />
                    {mark(checked)}
                    <span className="truncate">{note.title}</span>
                  </label>
                );
              })}
            </div>
          )}
        </fieldset>

        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
          <div className="space-y-2">
            <label htmlFor="exam-question-count" className={cn('block', EYEBROW)}>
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
              className="lh-input w-full rounded-lg border bg-background px-2 py-1.5 tabular-nums text-foreground outline-none focus:ring-1 focus:ring-ring"
            />
          </div>

          <fieldset className="space-y-2">
            <legend className={cn('mb-2', EYEBROW)}>{t.exams.kindsLabel}</legend>
            <div className="flex flex-col gap-2">
              {(
                [
                  ['multiple_choice', t.exams.kindMultipleChoice],
                  ['open', t.exams.kindOpen],
                ] as const
              ).map(([kind, label]) => (
                <label key={kind} className={optionRow(kinds.includes(kind))}>
                  <input
                    type="checkbox"
                    checked={kinds.includes(kind)}
                    disabled={isCreating}
                    onChange={() => toggleKind(kind)}
                    className="sr-only"
                  />
                  {mark(kinds.includes(kind))}
                  <span>{label}</span>
                </label>
              ))}
            </div>
          </fieldset>
        </div>

        {aiNotConfigured ? (
          <Notice>
            {t.exams.aiNotConfiguredPrefix}{' '}
            <Link to="/settings" className="text-foreground underline underline-offset-2">
              {t.exams.aiNotConfiguredLink}
            </Link>
          </Notice>
        ) : null}

        {formError ? <Notice>{formError}</Notice> : null}

        {isCreating ? <Notice role="status">{t.exams.generatingStatus}</Notice> : null}

        <div className="flex justify-end">
          <Button type="submit" size="sm" disabled={isCreating || notes.length === 0}>
            {isCreating ? t.exams.creatingButton : t.exams.createButton}
          </Button>
        </div>
      </form>

      <div className="mx-auto max-w-3xl space-y-8">
      {confirmDeleteId ? (
        <ConfirmDeleteDialog
          title={t.exams.deleteExam}
          body={exams.find((exam) => exam.id === confirmDeleteId)?.title ?? ''}
          confirmLabel={t.exams.confirmDelete}
          cancelLabel={t.exams.cancelDelete}
          busy={isDeleting}
          failure={deleteError}
          onConfirm={() => void handleDelete(confirmDeleteId)}
          onClose={() => {
            setConfirmDeleteId(null);
            setDeleteError(null);
          }}
        />
      ) : null}

      {examsQuery.status === 'error' ? (
        <ErrorLine
          message={examsQuery.errorMessage ?? ''}
          retryLabel={t.common.retry}
          onRetry={() => void examsQuery.refresh()}
        />
      ) : examsQuery.status === 'loading' && examsQuery.data === null ? (
        <p role="status" className="text-xs text-muted-foreground/70">
          {t.exams.loading}
        </p>
      ) : exams.length === 0 ? (
        <EmptyState title={t.exams.emptyTitle} description={t.exams.emptyDescription} />
      ) : (
        <div className="space-y-3">
          <div className={cn('px-3', EYEBROW)}>{t.exams.heading}</div>
          <ul aria-label={t.exams.listLabel} className="flex flex-col gap-1">
            {exams.map((exam) => {
              const isSubmitted = exam.submittedAt !== null;
              const scorePercent = exam.score !== null ? `${Math.round(exam.score * 100)}%` : null;
              return (
                <li
                  key={exam.id}
                  className="flex flex-wrap items-center justify-between gap-4 rounded-lg px-3 py-2 transition-colors hover:bg-accent/50"
                >
                  <div className="min-w-0 space-y-0.5">
                    <Link to={`/exams/${exam.id}`} className="block truncate text-sm">
                      {exam.title}
                    </Link>
                    <div className="flex flex-wrap items-center gap-3 text-xs tabular-nums text-muted-foreground">
                      <span>
                        {t.exams.createdLabel}: {dateFormatter.format(new Date(exam.createdAt))}
                      </span>
                      <StatusBadge
                        text={isSubmitted ? t.exams.statusSubmitted : t.exams.statusPending}
                        color={isSubmitted ? 'var(--lh-success)' : undefined}
                      />
                      {scorePercent !== null ? (
                        <span className="font-mono text-foreground">
                          {t.exams.scoreLabel}: {scorePercent}
                        </span>
                      ) : null}
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <Button asChild variant="outline" size="xs">
                      <Link to={`/exams/${exam.id}`}>{isSubmitted ? t.exams.reviewExam : t.exams.openExam}</Link>
                    </Button>
                    <button
                      type="button"
                      aria-label={`${t.exams.deleteExam} ${exam.title}`}
                      onClick={() => setConfirmDeleteId(exam.id)}
                      className="px-1 text-xs text-muted-foreground/70 hover:text-error"
                    >
                      ×
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      )}
      </div>
    </section>
  );
}
