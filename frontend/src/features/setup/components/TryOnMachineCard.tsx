import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, Square } from 'lucide-react';
import { type RefObject, useEffect, useMemo, useState } from 'react';
import { useForm } from 'react-hook-form';
import { useChatSetup } from '@/features/chat/hooks/useChatSetup';
import { useGenerationStream } from '@/features/chat/hooks/useGenerationStream';
import { createPromptFormSchema, type PromptFormValues } from '@/features/chat/schemas';
import { buildModelFilePath } from '@/features/downloads/schemas';
import { getLocale, useLanguage } from '@/lib/i18n';
import { describeVerdict, formatTokensPerSecond } from '../format';
import type { FitEstimate } from '../schemas';

export interface TryOnMachineCardProps {
  modelId: string;
  fitEstimate: FitEstimate | null;
  promptInputRef?: RefObject<HTMLTextAreaElement>;
}

export function TryOnMachineCard({
  modelId,
  fitEstimate,
  promptInputRef,
}: TryOnMachineCardProps) {
  const { language, t } = useLanguage();
  const setup = useChatSetup();
  const stream = useGenerationStream();
  // Component state only: never persisted to localStorage (no backend endpoint yet).
  const [measuredAt, setMeasuredAt] = useState<Date | null>(null);
  const [hasModelNameError, setHasModelNameError] = useState(false);

  const schema = useMemo(() => createPromptFormSchema(t), [t]);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<PromptFormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      prompt: '',
      maxTokens: 256,
      context: fitEstimate?.context ?? 4096,
      promptFormat: 'chat',
    },
  });

  const { engineDownloads, setSelectedModelFile } = setup;

  // Pre-select a downloaded file belonging to this model when available.
  useEffect(() => {
    const match = engineDownloads.find((d) => d.modelId === modelId);
    if (match) {
      setSelectedModelFile(buildModelFilePath(match));
    }
  }, [modelId, engineDownloads, setSelectedModelFile]);

  useEffect(() => {
    if (stream.phase === 'succeeded' && stream.measurement) {
      setMeasuredAt(new Date());
    }
  }, [stream.phase, stream.measurement]);

  const savedDateFormatter = useMemo(
    () =>
      new Intl.DateTimeFormat(getLocale(language), {
        day: '2-digit',
        month: 'short',
        hour: '2-digit',
        minute: '2-digit',
      }),
    [language],
  );

  const isRunning = stream.phase === 'starting' || stream.phase === 'streaming';
  const hasEngines = setup.engines.length > 0;
  const canRun =
    hasEngines &&
    !isRunning &&
    (setup.isSelfServedEngine || setup.isServerEngine || setup.selectedModelFile.length > 0);

  const estimatedTps = fitEstimate?.tokensPerSecond ?? setup.fitEstimate?.tokensPerSecond ?? null;
  const activeVerdict = fitEstimate?.verdict ?? setup.fitEstimate?.verdict ?? null;

  const onSubmit = handleSubmit(async (values) => {
    if (!setup.selectedEngineName) {
      return;
    }
    setMeasuredAt(null);

    if (setup.isSelfServedEngine) {
      setHasModelNameError(false);
      await stream.start({
        engine: setup.selectedEngineName,
        prompt: values.prompt,
        maxTokens: values.maxTokens,
        context: values.context,
        promptFormat: values.promptFormat,
      });
      return;
    }

    if (setup.isServerEngine) {
      const trimmed = setup.modelName.trim();
      if (!trimmed) {
        setHasModelNameError(true);
        return;
      }
      setHasModelNameError(false);
      await stream.start({
        engine: setup.selectedEngineName,
        modelName: trimmed,
        prompt: values.prompt,
        maxTokens: values.maxTokens,
        context: values.context,
        promptFormat: values.promptFormat,
      });
      return;
    }

    if (!setup.selectedModelFile) {
      return;
    }

    await stream.start({
      engine: setup.selectedEngineName,
      modelFile: setup.selectedModelFile,
      prompt: values.prompt,
      maxTokens: values.maxTokens,
      context: values.context,
      promptFormat: values.promptFormat,
    });
  });

  const promptReg = register('prompt');

  return (
    <section
      aria-labelledby="try-on-machine-heading"
      className="space-y-4 rounded-panel border border-border bg-surface p-5"
    >
      <div>
        <h2 id="try-on-machine-heading" className="text-[15px] font-semibold text-ink">
          {t.setup.tryCard.heading}
        </h2>
        <p className="mt-0.5 text-[12px] text-muted">{t.setup.tryCard.subtitle}</p>
      </div>

      {setup.loadStatus === 'error' ? (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-field border border-bannerErrorBorder bg-bannerErrorBg p-3 text-xs text-bannerErrorTitle"
        >
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-danger" aria-hidden="true" />
          <span>{setup.loadError ?? t.setup.tryCard.loadErrorFallback}</span>
        </div>
      ) : null}

      <form onSubmit={(event) => void onSubmit(event)} noValidate className="space-y-3">
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="try-engine" className="block text-[11.5px] font-medium text-muted">
              {t.setup.tryCard.engineLabel}
            </label>
            <select
              id="try-engine"
              value={setup.selectedEngineName}
              disabled={!hasEngines || isRunning}
              onChange={(event) => setup.setSelectedEngineName(event.target.value)}
              className="mt-1 w-full rounded-control border border-border bg-page px-2.5 py-2 text-xs text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/30 disabled:opacity-50"
            >
              {!hasEngines ? <option value="">{t.setup.tryCard.noEnginesOption}</option> : null}
              {setup.engines.map((engine) => (
                <option key={engine.name} value={engine.name}>
                  {engine.name} ·{' '}
                  {engine.installed
                    ? t.setup.tryCard.engineInstalled
                    : t.setup.tryCard.engineDeclared}
                </option>
              ))}
            </select>
          </div>

          {setup.isServerEngine && !setup.isSelfServedEngine ? (
            <div>
              <label
                htmlFor="try-served-model"
                className="block text-[11.5px] font-medium text-muted"
              >
                {t.setup.tryCard.servedModelLabel}
              </label>
              <input
                id="try-served-model"
                type="text"
                value={setup.modelName}
                onChange={(event) => {
                  setup.setModelName(event.target.value);
                  setHasModelNameError(false);
                }}
                placeholder={t.setup.tryCard.servedModelPlaceholder}
                className="mt-1 w-full rounded-control border border-border bg-page px-2.5 py-2 font-mono text-xs text-ink placeholder:text-faint focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/30"
              />
              {hasModelNameError ? (
                <p className="mt-1 text-[11.5px] text-danger">
                  {t.setup.tryCard.servedModelRequired}
                </p>
              ) : null}
            </div>
          ) : (
            <div>
              <label
                htmlFor="try-downloaded-file"
                className="block text-[11.5px] font-medium text-muted"
              >
                {t.setup.tryCard.downloadedFileLabel}
              </label>
              <select
                id="try-downloaded-file"
                value={setup.selectedModelFile}
                disabled={setup.engineDownloads.length === 0 || isRunning}
                onChange={(event) => setup.setSelectedModelFile(event.target.value)}
                className="mt-1 w-full rounded-control border border-border bg-page px-2.5 py-2 font-mono text-xs text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/30 disabled:opacity-50"
              >
                {setup.engineDownloads.length === 0 ? (
                  <option value="">{t.setup.tryCard.downloadFirstOption}</option>
                ) : (
                  setup.engineDownloads.map((download) => {
                    const path = buildModelFilePath(download);
                    return (
                      <option key={download.id} value={path}>
                        {download.fileName || download.modelId}
                      </option>
                    );
                  })
                )}
              </select>
            </div>
          )}
        </div>

        <div>
          <label htmlFor="try-prompt" className="block text-[11.5px] font-medium text-muted">
            {t.setup.tryCard.promptLabel}
          </label>
          <textarea
            id="try-prompt"
            rows={2}
            autoComplete="off"
            placeholder={t.setup.tryCard.promptPlaceholder}
            aria-invalid={errors.prompt ? 'true' : 'false'}
            {...promptReg}
            ref={(el) => {
              promptReg.ref(el);
              if (promptInputRef && 'current' in promptInputRef) {
                (promptInputRef as { current: HTMLTextAreaElement | null }).current = el;
              }
            }}
            className="mt-1 w-full rounded-field border border-border bg-page px-3 py-2 text-[13px] text-ink placeholder:text-faint focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/30"
          />
          {errors.prompt ? (
            <p className="mt-1 text-[11.5px] text-danger">{errors.prompt.message}</p>
          ) : null}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <span className="font-mono text-xs tabular-nums text-muted">
            {t.setup.tryCard.estimatedPrefix} {formatTokensPerSecond(estimatedTps, language, t)}
            {activeVerdict ? ` · ${describeVerdict(activeVerdict, t).label}` : ''}
          </span>

          <div className="flex items-center gap-2">
            {isRunning ? (
              <button
                type="button"
                disabled={stream.isCancelling}
                onClick={() => void stream.cancel()}
                className="inline-flex items-center gap-1.5 rounded-control border border-bannerErrorBorder bg-bannerErrorBg px-3 py-1.5 text-xs font-medium text-bannerErrorTitle"
              >
                <Square className="h-3 w-3" aria-hidden="true" />
                <span>{t.common.cancel}</span>
              </button>
            ) : null}
            <button
              type="submit"
              disabled={!canRun}
              className="rounded-control bg-accent px-3.5 py-2 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50"
            >
              {isRunning ? t.setup.tryCard.runningButton : t.setup.tryCard.runButton}
            </button>
          </div>
        </div>
      </form>

      {stream.errorMessage ? (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-field border border-bannerErrorBorder bg-bannerErrorBg p-3 text-xs text-bannerErrorTitle"
        >
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-danger" aria-hidden="true" />
          <span>{stream.errorMessage}</span>
        </div>
      ) : null}

      {stream.replyText.length > 0 || stream.measurement ? (
        <div
          aria-live="polite"
          className="space-y-2.5 rounded-field border border-border bg-page p-3.5"
        >
          {stream.replyText.length > 0 ? (
            <p className="whitespace-pre-wrap break-words text-[13px] leading-relaxed text-ink">
              {stream.replyText}
            </p>
          ) : null}

          {stream.measurement ? (
            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-2 font-mono text-[11.5px] tabular-nums">
              <div className="flex flex-wrap items-center gap-3">
                <span className="font-semibold text-ok">
                  {t.setup.tryCard.measuredPrefix}{' '}
                  {formatTokensPerSecond(stream.measurement.tokensPerSecond, language, t)}
                </span>
                <span className="text-muted">
                  {t.setup.tryCard.estimatedPrefix}{' '}
                  {formatTokensPerSecond(estimatedTps, language, t)}
                </span>
              </div>
              {measuredAt ? (
                <span className="text-accent">
                  {t.setup.tryCard.savedOnCardPrefix} · {savedDateFormatter.format(measuredAt)}
                </span>
              ) : null}
            </div>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
