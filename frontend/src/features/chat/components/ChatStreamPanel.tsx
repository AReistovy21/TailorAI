import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, Gauge, Send, Square } from 'lucide-react';
import { useEffect, useMemo } from 'react';
import { useForm } from 'react-hook-form';
import { Badge, type BadgeVariant } from '@/components/ui/badge';
import { Progress } from '@/components/ui/progress';
import type { JobStatus } from '@/features/jobs/api';
import type { ValidationErrorItem } from '@/lib/http';
import { useLanguage } from '@/lib/i18n';
import type { TranslationDictionary } from '@/lib/i18n/it';
import { formatCount, formatTokensPerSecond } from '../format';
import type { GenerationPhase } from '../hooks/useGenerationStream';
import {
  createPromptFormSchema,
  type GenerationMeasurement,
  type PromptFormValues,
} from '../schemas';

export interface ChatStreamPanelProps {
  phase: GenerationPhase;
  jobStatus: JobStatus | null;
  progress: number;
  statusMessage: string | null;
  replyText: string;
  measurement: GenerationMeasurement | null;
  estimatedTokensPerSecond: number | null;
  isServerEngine: boolean;
  errorMessage: string | null;
  validationErrors: ValidationErrorItem[];
  isCancelling: boolean;
  canGenerate: boolean;
  onContextChange: (context: number) => void;
  onSubmitPrompt: (values: PromptFormValues) => Promise<void>;
  onCancelGeneration: () => Promise<void>;
}

function resolveStatusBadge(
  phase: GenerationPhase,
  jobStatus: JobStatus | null,
  measurement: GenerationMeasurement | null,
  t: TranslationDictionary,
): { label: string; variant: BadgeVariant } {
  if (phase === 'cancelled' || jobStatus === 'cancelled') {
    return { label: t.chat.stream.statusCancelled, variant: 'warning' };
  }
  if (phase === 'error' || jobStatus === 'failed') {
    return { label: t.chat.stream.statusError, variant: 'danger' };
  }
  if (phase === 'succeeded' || jobStatus === 'succeeded') {
    if (measurement?.warning === 'empty_answer') {
      return { label: t.chat.stream.statusEmptyAnswer, variant: 'warning' };
    }
    return { label: t.chat.stream.statusCompleted, variant: 'success' };
  }
  if (jobStatus === 'running' || phase === 'streaming') {
    return { label: t.chat.stream.statusRunning, variant: 'info' };
  }
  return { label: t.chat.stream.statusQueued, variant: 'neutral' };
}

export function ChatStreamPanel({
  phase,
  jobStatus,
  progress,
  statusMessage,
  replyText,
  measurement,
  estimatedTokensPerSecond,
  isServerEngine,
  errorMessage,
  validationErrors,
  isCancelling,
  canGenerate,
  onContextChange,
  onSubmitPrompt,
  onCancelGeneration,
}: ChatStreamPanelProps) {
  const { language, t } = useLanguage();
  const schema = useMemo(() => createPromptFormSchema(t), [t]);

  const {
    register,
    handleSubmit,
    setError,
    watch,
    formState: { errors },
  } = useForm<PromptFormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      prompt: '',
      maxTokens: 256,
      context: 4096,
      promptFormat: 'chat',
    },
  });

  const watchedContext = watch('context');
  useEffect(() => {
    const numeric = Number(watchedContext);
    if (Number.isInteger(numeric) && numeric >= 256 && numeric <= 131072) {
      onContextChange(numeric);
    }
  }, [watchedContext, onContextChange]);

  useEffect(() => {
    for (const item of validationErrors) {
      const field = item.loc[item.loc.length - 1];
      if (
        field === 'prompt' ||
        field === 'maxTokens' ||
        field === 'context' ||
        field === 'promptFormat'
      ) {
        setError(field, { type: 'server', message: item.msg });
      }
    }
  }, [validationErrors, setError]);

  const isRunning = phase === 'starting' || phase === 'streaming';
  const hasEmptyAnswerWarning =
    phase === 'succeeded' && measurement?.warning === 'empty_answer';
  const statusBadge = resolveStatusBadge(phase, jobStatus, measurement, t);

  const estimatedLabel = isServerEngine
    ? t.common.unavailable
    : formatTokensPerSecond(estimatedTokensPerSecond, language, t);

  const measuredLabel = measurement
    ? measurement.tokensPerSecond !== null
      ? formatTokensPerSecond(measurement.tokensPerSecond, language, t)
      : t.chat.stream.measuredUnavailableLt2
    : isRunning
      ? t.chat.stream.measuring
      : t.chat.stream.waiting;

  return (
    <div className="space-y-4">
      <section
        aria-labelledby="chat-metrics-heading"
        className="grid gap-3 sm:grid-cols-2"
      >
        <h2 id="chat-metrics-heading" className="sr-only">
          {t.chat.stream.metricsAriaLabel}
        </h2>
        <div className="rounded-2xl border border-borderSubtle bg-surface p-4">
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-1.5 text-xs font-medium text-[#94A3B8]">
              <Gauge className="h-3.5 w-3.5 text-primaryBright" aria-hidden="true" />
              <span>{t.chat.stream.speedLabel}</span>
            </span>
            <Badge variant="info">{t.chat.stream.estimatedBadge}</Badge>
          </div>
          <p className="mt-2 font-mono text-2xl font-semibold tabular-nums text-[#F8FAFC]">
            {estimatedLabel}
          </p>
          <p className="mt-1 text-xs text-[#64748B]">
            {isServerEngine ? t.chat.stream.serverEstimateHint : t.chat.stream.localEstimateHint}
          </p>
        </div>

        <div className="rounded-2xl border border-borderSubtle bg-surface p-4">
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-1.5 text-xs font-medium text-[#94A3B8]">
              <Gauge className="h-3.5 w-3.5 text-statusSuccess" aria-hidden="true" />
              <span>{t.chat.stream.speedLabel}</span>
            </span>
            <Badge variant={measurement ? 'success' : 'neutral'}>
              {t.chat.stream.measuredBadge}
            </Badge>
          </div>
          <p className="mt-2 font-mono text-2xl font-semibold tabular-nums text-[#F8FAFC]">
            {measuredLabel}
          </p>
          {measurement ? (
            <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-[#94A3B8]">
              <span className="font-mono tabular-nums">
                {formatCount(measurement.tokens, language)} {t.chat.stream.tokensSuffix}
              </span>
              <Badge variant={measurement.calibrated ? 'success' : 'neutral'}>
                {measurement.calibrated
                  ? t.chat.stream.vramCalibrated
                  : t.chat.stream.vramNotCalibrated}
              </Badge>
            </div>
          ) : (
            <p className="mt-1 text-xs text-[#64748B]">{t.chat.stream.availableAfterDecode}</p>
          )}
        </div>
      </section>

      <section
        aria-labelledby="chat-reply-heading"
        className="rounded-2xl border border-borderSubtle bg-surface p-5"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2
            id="chat-reply-heading"
            className="text-balance text-sm font-semibold text-[#F8FAFC]"
          >
            {t.chat.stream.replyHeading}
          </h2>
          {phase !== 'idle' ? (
            <div className="flex items-center gap-2">
              <Badge variant={statusBadge.variant}>{statusBadge.label}</Badge>
              <span className="font-mono text-xs tabular-nums text-[#94A3B8]">
                {progress}%
              </span>
            </div>
          ) : null}
        </div>

        {phase !== 'idle' ? (
          <div className="mt-3 space-y-1.5">
            <Progress value={progress} label={t.chat.stream.progressAriaLabel} />
            {statusMessage && !(hasEmptyAnswerWarning && statusMessage === 'Completato') ? (
              <p className="text-xs text-[#94A3B8]">{statusMessage}</p>
            ) : null}
          </div>
        ) : null}

        {phase === 'error' && errorMessage ? (
          <div
            role="alert"
            className="mt-3 flex items-start gap-2 rounded-xl border border-statusDanger/40 bg-statusDanger/10 p-3 text-sm text-statusDanger"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{errorMessage}</span>
          </div>
        ) : null}

        {phase === 'cancelled' && errorMessage ? (
          <div
            role="status"
            className="mt-3 flex items-start gap-2 rounded-xl border border-statusWarning/40 bg-statusWarning/10 p-3 text-sm text-statusWarning"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{errorMessage}</span>
          </div>
        ) : null}

        {hasEmptyAnswerWarning ? (
          <div
            role="status"
            className="mt-3 flex items-start gap-2 rounded-xl border border-statusWarning/40 bg-statusWarning/10 p-3 text-sm text-statusWarning"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <div className="space-y-1">
              <p className="font-medium">{t.chat.stream.emptyAnswerTitle}</p>
              <p className="text-xs text-amber-200/90">{t.chat.stream.emptyAnswerHint}</p>
            </div>
          </div>
        ) : null}

        <div
          aria-live="polite"
          className="mt-4 min-h-[180px] rounded-xl border border-borderSubtle bg-canvas p-4 text-sm leading-relaxed text-[#F8FAFC]"
        >
          {replyText.length > 0 ? (
            <p className="whitespace-pre-wrap break-words">
              {replyText}
              {isRunning ? (
                <span
                  aria-hidden="true"
                  className="ml-0.5 inline-block h-4 w-1.5 animate-pulse bg-primaryBright align-middle motion-reduce:animate-none"
                />
              ) : null}
            </p>
          ) : isRunning ? (
            <p className="text-[#94A3B8]">
              {progress === 0 ? t.chat.stream.coldLoadStatus : t.chat.stream.waitingFirstTokens}
            </p>
          ) : hasEmptyAnswerWarning ? (
            <p className="text-[#94A3B8]">{t.chat.stream.noTokensGenerated}</p>
          ) : (
            <p className="text-[#64748B]">{t.chat.stream.emptyPromptHint}</p>
          )}
        </div>

        <form
          onSubmit={(event) => void handleSubmit(onSubmitPrompt)(event)}
          noValidate
          className="mt-5 space-y-4 border-t border-borderSubtle pt-4"
        >
          <div>
            <label
              htmlFor="chat-prompt"
              className="block text-xs font-medium text-[#94A3B8]"
            >
              {t.chat.stream.promptLabel}
            </label>
            <textarea
              id="chat-prompt"
              rows={3}
              autoComplete="off"
              placeholder={t.chat.stream.promptPlaceholder}
              aria-invalid={errors.prompt ? true : undefined}
              aria-describedby={errors.prompt ? 'chat-prompt-error' : undefined}
              {...register('prompt')}
              className="mt-1.5 w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 text-sm text-[#F8FAFC] placeholder:text-[#64748B] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
            />
            {errors.prompt ? (
              <p id="chat-prompt-error" className="mt-1 text-xs text-statusDanger">
                {errors.prompt.message}
              </p>
            ) : null}
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label
                htmlFor="chat-max-tokens"
                className="block text-xs font-medium text-[#94A3B8]"
              >
                {t.chat.stream.maxTokensLabel}
              </label>
              <input
                id="chat-max-tokens"
                type="number"
                inputMode="numeric"
                min={1}
                max={2048}
                autoComplete="off"
                aria-invalid={errors.maxTokens ? true : undefined}
                aria-describedby={errors.maxTokens ? 'chat-max-tokens-error' : undefined}
                {...register('maxTokens')}
                className="mt-1.5 w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 font-mono text-sm tabular-nums text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
              />
              {errors.maxTokens ? (
                <p id="chat-max-tokens-error" className="mt-1 text-xs text-statusDanger">
                  {errors.maxTokens.message}
                </p>
              ) : null}
            </div>

            <div>
              <label
                htmlFor="chat-context"
                className="block text-xs font-medium text-[#94A3B8]"
              >
                {t.chat.stream.contextWindowLabel}
              </label>
              <input
                id="chat-context"
                type="number"
                inputMode="numeric"
                min={256}
                max={131072}
                autoComplete="off"
                aria-invalid={errors.context ? true : undefined}
                aria-describedby={errors.context ? 'chat-context-error' : undefined}
                {...register('context')}
                className="mt-1.5 w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 font-mono text-sm tabular-nums text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
              />
              {errors.context ? (
                <p id="chat-context-error" className="mt-1 text-xs text-statusDanger">
                  {errors.context.message}
                </p>
              ) : null}
            </div>
          </div>

          <fieldset aria-describedby="chat-prompt-format-help" className="space-y-2">
            <legend className="block text-xs font-medium text-[#94A3B8]">
              {t.chat.stream.promptFormatLegend}
            </legend>
            <div className="grid gap-2 sm:grid-cols-2">
              <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-borderSubtle bg-elevated px-3 py-2 text-xs text-[#F8FAFC] transition-colors hover:border-borderHover has-[:checked]:border-primary has-[:checked]:bg-primary/10 has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-primaryBright">
                <input
                  type="radio"
                  value="chat"
                  {...register('promptFormat')}
                  className="h-3.5 w-3.5 accent-primary focus-visible:outline-none"
                />
                <span>{t.chat.stream.formatChatLabel}</span>
              </label>
              <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-borderSubtle bg-elevated px-3 py-2 text-xs text-[#F8FAFC] transition-colors hover:border-borderHover has-[:checked]:border-primary has-[:checked]:bg-primary/10 has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-primaryBright">
                <input
                  type="radio"
                  value="raw"
                  {...register('promptFormat')}
                  className="h-3.5 w-3.5 accent-primary focus-visible:outline-none"
                />
                <span>{t.chat.stream.formatRawLabel}</span>
              </label>
            </div>
            <p id="chat-prompt-format-help" className="text-xs text-[#64748B]">
              {t.chat.stream.formatHelp}
            </p>
            {errors.promptFormat ? (
              <p className="text-xs text-statusDanger">{errors.promptFormat.message}</p>
            ) : null}
          </fieldset>

          <div className="flex flex-wrap items-center justify-end gap-2">
            {isRunning ? (
              <button
                type="button"
                disabled={isCancelling}
                onClick={() => void onCancelGeneration()}
                className="inline-flex items-center gap-1.5 rounded-lg border border-statusDanger/50 bg-statusDanger/15 px-4 py-2 text-xs font-medium text-statusDanger transition-colors hover:bg-statusDanger/25 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-statusDanger disabled:opacity-50"
              >
                <Square className="h-3.5 w-3.5" aria-hidden="true" />
                <span>
                  {isCancelling ? t.chat.stream.cancellingButton : t.chat.stream.cancelButton}
                </span>
              </button>
            ) : null}
            <button
              type="submit"
              disabled={!canGenerate || isRunning}
              className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-primaryBright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright disabled:opacity-50"
            >
              <Send className="h-3.5 w-3.5" aria-hidden="true" />
              <span>
                {isRunning ? t.chat.stream.generatingButton : t.chat.stream.submitButton}
              </span>
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
