import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { ArrowLeft, CheckCircle2, Loader2 } from 'lucide-react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { MarkdownView } from '@/components/ui/MarkdownView';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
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
      <p role="status" className="text-[13px] text-muted-foreground">
        {t.exams.detail.loading}
      </p>
    );
  }

  if (loadState === 'not_found' || !exam) {
    return (
      <div className="rounded-panel border border-border bg-surface p-8 text-center space-y-3">
        <h1 className="text-base font-semibold text-ink">{t.exams.detail.notFoundTitle}</h1>
        <p className="text-[13px] text-muted-foreground">{t.exams.detail.notFoundDescription}</p>
        <Link
          to="/exams"
          className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-[13px] font-medium text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          <span>{t.exams.detail.backToList}</span>
        </Link>
      </div>
    );
  }

  if (loadState === 'error') {
    return (
      <div role="alert" className="rounded-panel border border-border bg-surface p-5 space-y-3">
        <p className="text-[13px] text-danger">{loadError}</p>
        <button
          type="button"
          onClick={() => void loadExam()}
          className="rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-[13px] text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {t.common.retry}
        </button>
      </div>
    );
  }

  const isReviewMode = exam.submittedAt !== null;

  return (
    <section aria-labelledby="exam-detail-heading" className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <Link
            to="/exams"
            className="inline-flex items-center gap-1.5 text-[12.5px] text-muted-foreground hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.exams.detail.backToList}</span>
          </Link>
          <h1 id="exam-detail-heading" className="text-xl font-semibold text-ink">
            {exam.title}
          </h1>
        </div>

        {isReviewMode ? (
          <div className="rounded-panel border border-border bg-surface px-4 py-3 text-right">
            <p className="text-[12px] text-muted-foreground">{t.exams.detail.reviewHeading}</p>
            <p className="flex items-center justify-end gap-2 font-mono text-2xl font-semibold tabular-nums text-ok">
              <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
              <span>{formatPercent(exam.score)}</span>
            </p>
            <p className="text-[11px] text-muted-foreground">{t.exams.detail.totalScoreLabel}</p>
          </div>
        ) : null}
      </header>

      {isReviewMode ? (
        <ol className="space-y-4">
          {exam.questions.map((question, idx) => {
            const userChoice =
              question.kind === 'multiple_choice'
                ? resolveChoiceLabel(question, question.answer)
                : question.answer;
            const correctChoice =
              question.kind === 'multiple_choice' &&
              question.correctIndex !== null &&
              question.options
                ? (question.options[question.correctIndex] ?? null)
                : null;

            return (
              <li
                key={question.id}
                className="rounded-panel border border-border bg-surface p-5 space-y-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1">
                    <span className="text-[12px] font-medium text-muted-foreground">
                      {t.exams.detail.questionPrefix} {idx + 1} ·{' '}
                      {question.kind === 'multiple_choice'
                        ? t.exams.detail.multipleChoiceLabel
                        : t.exams.detail.openLabel}
                    </span>
                    <MarkdownView content={question.prompt} />
                  </div>
                  <span className="rounded-full bg-raised px-3 py-1 font-mono text-xs font-semibold tabular-nums text-ink">
                    {t.exams.detail.questionScoreLabel}: {formatPercent(question.score)}
                  </span>
                </div>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div className="rounded-field border border-border bg-page p-3 space-y-1">
                    <p className="text-[11.5px] font-medium text-muted-foreground">
                      {t.exams.detail.yourAnswerLabel}
                    </p>
                    {userChoice && userChoice.trim().length > 0 ? (
                      <MarkdownView content={userChoice} />
                    ) : (
                      <p className="text-[13px] italic text-muted-foreground">
                        {t.exams.detail.noAnswerLabel}
                      </p>
                    )}
                  </div>

                  <div className="rounded-field border border-ok/30 bg-ok/5 p-3 space-y-1">
                    <p className="text-[11.5px] font-medium text-ok">
                      {question.kind === 'multiple_choice'
                        ? t.exams.detail.correctAnswerLabel
                        : t.exams.detail.referenceAnswerLabel}
                    </p>
                    {question.kind === 'multiple_choice' ? (
                      correctChoice ? (
                        <MarkdownView content={correctChoice} />
                      ) : null
                    ) : question.referenceAnswer ? (
                      <MarkdownView content={question.referenceAnswer} />
                    ) : null}
                  </div>
                </div>

                {question.feedback ? (
                  <div className="rounded-field border border-border bg-elevated p-3 space-y-1">
                    <p className="text-[11.5px] font-medium text-muted-foreground">
                      {t.exams.detail.feedbackLabel}
                    </p>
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
              <li
                key={question.id}
                className="rounded-panel border border-border bg-surface p-5 space-y-3"
              >
                <div className="space-y-1">
                  <span className="text-[12px] font-medium text-muted-foreground">
                    {t.exams.detail.questionPrefix} {idx + 1} ·{' '}
                    {question.kind === 'multiple_choice'
                      ? t.exams.detail.multipleChoiceLabel
                      : t.exams.detail.openLabel}
                  </span>
                  <MarkdownView content={question.prompt} />
                </div>

                {question.kind === 'multiple_choice' && question.options ? (
                  <fieldset className="space-y-2">
                    <legend className="sr-only">
                      {t.exams.detail.questionPrefix} {idx + 1}
                    </legend>
                    {question.options.map((option, optIdx) => {
                      const optValue = String(optIdx);
                      const checked = (answers[question.id] ?? '') === optValue;
                      return (
                        <label
                          key={optIdx}
                          className={`flex cursor-pointer items-start gap-2.5 rounded-field border px-3 py-2.5 text-[13px] transition-colors ${
                            checked
                              ? 'border-ring bg-accent text-ink'
                              : 'border-border bg-page text-ink hover:border-borderRaised'
                          }`}
                        >
                          <input
                            type="radio"
                            name={`question-${question.id}`}
                            value={optValue}
                            checked={checked}
                            disabled={isSubmitting}
                            onChange={() => handleAnswerChange(question.id, optValue)}
                            className="mt-0.5 h-4 w-4 border-borderRaised bg-raised text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                          />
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
                      className="w-full rounded-control border border-borderRaised bg-page px-3 py-2 text-[13px] text-ink placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                    />
                  </div>
                )}
              </li>
            ))}
          </ol>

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

          {submitError ? (
            <p role="alert" className="text-[13px] text-danger">
              {submitError}
            </p>
          ) : null}

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex items-center gap-2 rounded-control bg-primary px-4 py-2 text-[13px] font-semibold text-primary-foreground transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
            >
              {isSubmitting ? (
                <>
                  <Loader2
                    className="h-4 w-4 animate-spin motion-reduce:animate-none"
                    aria-hidden="true"
                  />
                  <span>{t.exams.detail.submittingButton}</span>
                </>
              ) : (
                <span>{t.exams.detail.submitButton}</span>
              )}
            </button>
          </div>
        </form>
      )}
    </section>
  );
}
