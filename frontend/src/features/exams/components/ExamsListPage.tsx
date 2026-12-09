// Form rows, lists and the delete dialog in the look of LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness): settings rows, question-dock option rows, delete-source-dialog; see NOTICE.md.
import { useCallback, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { ConfirmDeleteDialog, EmptyState, ErrorLine, EYEBROW, PageHeader } from '@/components/ui/page-kit';
import { StatusBadge } from '@/components/ui/status-badge';
import { StudyDashboard } from '@/features/study/components/StudyDashboard';
import { ApiError } from '@/lib/http';
import { getLocale, mapDomainErrorMessage, useLanguage, useT } from '@/lib/i18n';
import { useLabQuery } from '@/lib/useLabQuery';
import { cn } from '@/lib/utils';
import {
  deleteExam,
  listExams,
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
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const dateFormatter = new Intl.DateTimeFormat(getLocale(language), {
    dateStyle: 'medium',
    timeStyle: 'short',
  });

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

  const exams = examsQuery.data?.items ?? [];
  return (
    <section aria-labelledby="exams-heading" className="mx-auto max-w-6xl space-y-10">
      <PageHeader id="exams-heading" title={t.study.heading} subtitle={t.study.subtitle} />

      <StudyDashboard />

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
