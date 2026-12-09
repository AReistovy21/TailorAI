// Question cards, option rows and answered state in the look of LearnHarness question-dock.tsx, answered-card.tsx and confidence-rail.tsx (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { MarkdownView } from '@/components/ui/MarkdownView';
import { CARD, ErrorLine, EYEBROW, Notice } from '@/components/ui/page-kit';
import { StatusBadge } from '@/components/ui/status-badge';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { FromExamButton } from '@/features/stats/components/FromExamButton';
import { getExam, submitExam, type ExamDetail, type Question } from '../api';

function formatPercent(score: number | null): string {
  if (score === null) return '0%';
  return `${Math.round(score * 100)}%`;
}

function resolveChoiceLabel(question: Question, answerValue: string | null): string | null {
  if (answerValue === null || !question.options) return null;
  const idx = Number.parseInt(answerValue, 10);
  if (!Number.isFinite(idx) || idx < 0 || idx >= question.options.length) {
    return answerValue;
  }
  return question.options[idx] ?? answerValue;
}

export function ExamDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const t = useT();

  const [exam, setExam] = useState<ExamDetail | null>(null);
  const [loadState, setLoadState] = useState<'loading' | 'ready' | 'not_found' | 'error'>(
    'loading',
  );
  const [loadError, setLoadError] = useState<string | null>(null);

  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [aiNotConfigured, setAiNotConfigured] = useState(false);

  const loadExam = useCallback(async () => {
    if (!id) {
      setLoadState('not_found');
      return;
    }
    setLoadState('loading');
    setLoadError(null);
    try {
      const fetched = await getExam(id);
      setExam(fetched);
      const initialAnswers: Record<string, string> = {};
      for (const q of fetched.questions) {
        initialAnswers[q.id] = q.answer ?? '';
      }
      setAnswers(initialAnswers);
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
      setLoadError(mapDomainErrorMessage(error, t, t.exams.detail.loadError));
      setLoadState('error');
    }
  }, [id, navigate, t]);

  useEffect(() => {
    void loadExam();
  }, [loadExam]);

  const handleAnswerChange = (questionId: string, value: string) => {
    setAnswers((prev) => ({ ...prev, [questionId]: value }));
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!exam || isSubmitting) return;

    setSubmitError(null);
    setAiNotConfigured(false);
    setIsSubmitting(true);
    try {
      const payload = exam.questions.map((q) => ({
        questionId: q.id,
        answer: answers[q.id] ?? '',
      }));
      const graded = await submitExam(exam.id, payload);
      setExam(graded);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      if (error instanceof ApiError && error.code === 'ai_not_configured') {
        setAiNotConfigured(true);
      } else {
        setSubmitError(mapDomainErrorMessage(error, t, t.exams.detail.submitError));
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  if (loadState === 'loading') {
    return (
      <p role="status" className="text-xs text-muted-foreground/70">
        {t.exams.detail.loading}
      </p>
    );
  }

  if (loadState === 'not_found' || !exam) {
    return (
      <div className="mx-auto max-w-3xl space-y-3">
        <h1 className="font-title text-2xl">{t.exams.detail.notFoundTitle}</h1>
        <p className="text-xs text-muted-foreground">{t.exams.detail.notFoundDescription}</p>
        <Button asChild variant="outline" size="sm">
          <Link to="/exams">{t.exams.detail.backToList}</Link>
        </Button>
      </div>
    );
  }

  if (loadState === 'error') {
    return <ErrorLine message={loadError ?? ''} retryLabel={t.common.retry} onRetry={() => void loadExam()} />;
  }

  const isReviewMode = exam.submittedAt !== null;
  const questionLabel = (question: Question, idx: number) =>
    `${t.exams.detail.questionPrefix} ${idx + 1} · ${
      question.kind === 'multiple_choice' ? t.exams.detail.multipleChoiceLabel : t.exams.detail.openLabel
    }`;

  return (
    <section aria-labelledby="exam-detail-heading" className="mx-auto max-w-3xl space-y-6">
      <header className="space-y-3">
        <Button asChild variant="ghost" size="sm">
          <Link to="/exams">← {t.exams.detail.backToList}</Link>
        </Button>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <h1 id="exam-detail-heading" className="font-title text-2xl">
            {exam.title}
          </h1>
          {isReviewMode ? (
            <div className={cn(CARD, 'min-w-48 py-3')}>
              <p className={EYEBROW}>{t.exams.detail.reviewHeading}</p>
              <div className="mt-2 flex items-center gap-3" data-testid="exam-score">
                <div
                  aria-hidden
                  className="h-1.5 min-w-0 flex-1 overflow-hidden rounded-full border bg-background"
                >
                  <div className="h-full bg-success" style={{ width: formatPercent(exam.score) }} />
                </div>
                <span className="w-[4ch] shrink-0 text-center font-mono text-sm tabular-nums">
                  {formatPercent(exam.score)}
                </span>
              </div>
              <p className="mt-1 text-xs text-muted-foreground">{t.exams.detail.totalScoreLabel}</p>
              <div className="mt-3"><FromExamButton examId={exam.id} /></div>
            </div>
          ) : null}
        </div>
      </header>

      {isReviewMode ? (
        <ol className="space-y-4">
          {exam.questions.map((question, idx) => {
            const answered = question.answer !== null && question.answer.trim().length > 0;
            const choiceIdx = question.kind === 'multiple_choice' && answered ? Number.parseInt(question.answer ?? '', 10) : -1;
            const userChoice =
              question.kind === 'multiple_choice' ? resolveChoiceLabel(question, question.answer) : question.answer;

            return (
              <li key={question.id} className={cn(CARD, 'lh-card-enter')}>
                <div className={cn('mb-1 flex items-center gap-2', EYEBROW)}>
                  {questionLabel(question, idx)}
                  <StatusBadge
                    text={`${t.exams.detail.questionScoreLabel}: ${formatPercent(question.score)}`}
                    color={question.score !== null && question.score >= 1 ? 'var(--lh-success)' : undefined}
                  />
                </div>
                <div className="mb-3 font-medium">
                  <MarkdownView content={question.prompt} />
                </div>

                {question.kind === 'multiple_choice' && question.options ? (
                  <div className="flex flex-col gap-1.5 text-sm">
                    {question.options.map((option, optIdx) => {
                      const sel = optIdx === choiceIdx;
                      const key = optIdx === question.correctIndex;
                      return (
                        <div
                          key={optIdx}
                          data-state={sel ? (key ? 'correct' : 'wrong') : key ? 'key' : 'plain'}
                          className={cn(
                            'flex items-center gap-2 rounded-lg border px-3 py-1.5',
                            sel && key && 'border-success/60 bg-success/10',
                            sel && !key && 'border-error/60 bg-error/10',
                            !sel && key && 'border-success/40',
                          )}
                        >
                          <span
                            aria-hidden
                            className={cn('w-3 shrink-0 text-center text-xs', key ? 'text-success' : 'text-error')}
                          >
                            {key ? '✓' : sel ? '✗' : ''}
                          </span>
                          <span className={cn('min-w-0', !sel && 'text-muted-foreground')}>
                            <MarkdownView content={option} />
                          </span>
                        </div>
                      );
                    })}
                    {!answered ? (
                      <p className="mt-1 text-sm text-muted-foreground">{t.exams.detail.noAnswerLabel}</p>
                    ) : null}
                  </div>
                ) : (
                  <>
                    <div className="mb-1 text-xs text-muted-foreground">{t.exams.detail.yourAnswerLabel}</div>
                    {userChoice && userChoice.trim().length > 0 ? (
                      <div className="lh-prose whitespace-pre-wrap">“{userChoice}”</div>
                    ) : (
                      <p className="text-sm text-muted-foreground">{t.exams.detail.noAnswerLabel}</p>
                    )}
                    {question.referenceAnswer ? (
                      <div className="mt-3 rounded-lg bg-muted py-2 text-sm text-muted-foreground">
                        <span className="font-medium text-foreground">{t.exams.detail.referenceAnswerLabel}: </span>
                        <MarkdownView content={question.referenceAnswer} />
                      </div>
                    ) : null}
                  </>
                )}

                {question.feedback ? (
                  <div className="mt-3 rounded-lg bg-muted py-2 text-sm text-foreground/50">
                    <span className="font-medium text-muted-foreground">{t.exams.detail.feedbackLabel}: </span>
                    <MarkdownView content={question.feedback} />
                  </div>
                ) : null}
              </li>
            );
          })}
        </ol>
      ) : (
        <form onSubmit={(event) => void handleSubmit(event)} className="space-y-4">
          <ol className="space-y-4">
            {exam.questions.map((question, idx) => (
              <li key={question.id} className={CARD}>
                <div className={cn('mb-1', EYEBROW)}>{questionLabel(question, idx)}</div>
                <div className="mb-3 font-medium">
                  <MarkdownView content={question.prompt} />
                </div>

                {question.kind === 'multiple_choice' && question.options ? (
                  <fieldset className="flex flex-col gap-2 pb-2">
                    <legend className="sr-only">
                      {t.exams.detail.questionPrefix} {idx + 1}
                    </legend>
                    {question.options.map((option, optIdx) => {
                      const optValue = String(optIdx);
                      const checked = (answers[question.id] ?? '') === optValue;
                      return (
                        <label
                          key={optIdx}
                          className={cn(
                            'flex cursor-pointer items-center gap-3 rounded-lg border px-3 py-2 text-left text-sm transition-colors has-[:focus-visible]:border-ring',
                            checked ? 'border-primary bg-accent' : 'hover:bg-accent/50',
                          )}
                        >
                          <input
                            type="radio"
                            name={`question-${question.id}`}
                            value={optValue}
                            checked={checked}
                            disabled={isSubmitting}
                            onChange={() => handleAnswerChange(question.id, optValue)}
                            className="sr-only"
                          />
                          <span
                            aria-hidden
                            className={cn(
                              'flex size-4 shrink-0 items-center justify-center rounded-full border',
                              checked
                                ? 'border-primary bg-primary text-primary-foreground'
                                : 'border-muted-foreground/40',
                            )}
                          >
                            {checked ? <span className="size-1.5 rounded-full bg-current" /> : null}
                          </span>
                          <span className="min-w-0 flex-1">
                            <MarkdownView content={option} />
                          </span>
                        </label>
                      );
                    })}
                  </fieldset>
                ) : (
                  <div>
                    <label htmlFor={`open-${question.id}`} className="sr-only">
                      {t.exams.detail.questionPrefix} {idx + 1}
                    </label>
                    <textarea
                      id={`open-${question.id}`}
                      rows={4}
                      value={answers[question.id] ?? ''}
                      disabled={isSubmitting}
                      placeholder={t.exams.detail.openPlaceholder}
                      onChange={(event) => handleAnswerChange(question.id, event.target.value)}
                      className="lh-input w-full rounded-lg border bg-background px-3 py-2 text-foreground outline-none placeholder:text-muted-foreground focus:ring-1 focus:ring-ring"
                    />
                  </div>
                )}
              </li>
            ))}
          </ol>

          {aiNotConfigured ? (
            <Notice>
              {t.exams.aiNotConfiguredPrefix}{' '}
              <Link to="/settings" className="text-foreground underline underline-offset-2">
                {t.exams.aiNotConfiguredLink}
              </Link>
            </Notice>
          ) : null}

          {submitError ? <Notice>{submitError}</Notice> : null}

          <div className="flex justify-end">
            <Button type="submit" size="sm" disabled={isSubmitting}>
              {isSubmitting ? t.exams.detail.submittingButton : t.exams.detail.submitButton}
            </Button>
          </div>
        </form>
      )}
    </section>
  );
}
