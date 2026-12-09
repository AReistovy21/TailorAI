import { useCallback, useId, type FormEvent, type KeyboardEvent } from 'react';
import { Mic, MicOff, Send, Square } from 'lucide-react';
import { AI_MODEL_SUGGESTIONS, type AiProvider } from '@/features/settings/aiApi';
import { useT } from '@/lib/i18n';
import type { ModelChoice } from '../api';
import { useVoiceDictation } from '../hooks/useVoiceDictation';

interface TutorComposerProps {
  prompt: string;
  onPromptChange: (value: string) => void;
  onSend: () => void;
  isStreaming: boolean;
  onStopStreaming: () => void;
  configuredProviders: AiProvider[];
  selectedModel: ModelChoice | null;
  onModelChange: (next: ModelChoice) => void;
  totalTokens: number;
}

function formatTokenCount(tokens: number): string {
  if (tokens >= 1000) {
    return `${(tokens / 1000).toFixed(1)}k`;
  }
  return String(tokens);
}

export function TutorComposer({
  prompt,
  onPromptChange,
  onSend,
  isStreaming,
  onStopStreaming,
  configuredProviders,
  selectedModel,
  onModelChange,
  totalTokens,
}: TutorComposerProps) {
  const t = useT();
  const datalistId = useId();

  const handleFinalTranscript = useCallback(
    (chunk: string) => {
      const next = prompt.trim() ? `${prompt.trimEnd()} ${chunk}` : chunk;
      onPromptChange(next);
    },
    [onPromptChange, prompt],
  );

  const voice = useVoiceDictation(handleFinalTranscript);

  const displayText = voice.interimText
    ? prompt.trim()
      ? `${prompt.trimEnd()} ${voice.interimText}`
      : voice.interimText
    : prompt;

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (isStreaming || !prompt.trim()) return;
    if (voice.isRecording) voice.stop();
    onSend();
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      if (!isStreaming && prompt.trim()) {
        if (voice.isRecording) voice.stop();
        onSend();
      }
    }
  };

  const activeProvider = selectedModel?.provider ?? configuredProviders[0] ?? 'anthropic';
  const suggestions = AI_MODEL_SUGGESTIONS[activeProvider] ?? [];

  return (
    <form
      onSubmit={handleSubmit}
      className="border-t border-border bg-page/60 px-4 py-3 space-y-2.5"
      noValidate
    >
      <div className="flex items-end gap-2">
        <label htmlFor="tutor-message-input" className="sr-only">
          {t.tutor.inputLabel}
        </label>
        <textarea
          id="tutor-message-input"
          name="content"
          rows={2}
          value={displayText}
          onChange={(e) => onPromptChange(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={t.tutor.inputPlaceholder}
          className="min-h-[44px] flex-1 resize-y rounded-lg border border-borderRaised bg-surface px-3 py-2 text-[13.5px] text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        />

        {isStreaming ? (
          <button
            type="button"
            onClick={onStopStreaming}
            className="inline-flex items-center gap-1.5 rounded-control border border-danger/50 bg-danger/15 px-3.5 py-2.5 text-[13px] font-semibold text-danger transition-colors hover:bg-danger/25 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Square className="h-3.5 w-3.5 fill-current" aria-hidden="true" />
            <span>{t.tutor.stopStreaming}</span>
          </button>
        ) : (
          <button
            type="submit"
            disabled={!prompt.trim()}
            className="inline-flex items-center gap-1.5 rounded-control bg-primary px-4 py-2.5 text-[13px] font-semibold text-primary-foreground transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-40"
          >
            <Send className="h-4 w-4" aria-hidden="true" />
            <span>{t.tutor.sendButton}</span>
          </button>
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
        <div className="flex flex-wrap items-center gap-2.5">
          {totalTokens > 0 ? (
            <span className="font-mono text-[11.5px] text-muted-foreground tabular-nums">
              {formatTokenCount(totalTokens)} {t.tutor.tokensSuffix}
            </span>
          ) : null}

          <button
            type="button"
            disabled={!voice.isSupported}
            onClick={voice.toggle}
            aria-label={voice.isRecording ? t.tutor.voiceStop : t.tutor.voiceStart}
            aria-pressed={voice.isRecording}
            title={
              voice.isSupported
                ? voice.isRecording
                  ? t.tutor.voiceStop
                  : t.tutor.voiceStart
                : t.tutor.voiceUnsupported
            }
            className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11.5px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-40 ${
              voice.isRecording
                ? 'border-danger/60 bg-danger/10 text-danger'
                : 'border-border bg-surface text-muted-foreground hover:border-borderRaised hover:text-ink'
            }`}
          >
            {voice.isSupported ? (
              <Mic className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <MicOff className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            <span>{voice.isRecording ? t.tutor.voiceStop : t.tutor.voiceStart}</span>
            {voice.isRecording ? (
              <span className="inline-flex items-center gap-0.5" aria-hidden="true">
                <span className="h-1.5 w-1.5 rounded-full bg-danger animate-pulse motion-reduce:animate-none" />
                <span className="h-2.5 w-0.5 rounded-full bg-danger/80 animate-pulse motion-reduce:animate-none" />
                <span className="h-1.5 w-0.5 rounded-full bg-danger/60 animate-pulse motion-reduce:animate-none" />
              </span>
            ) : null}
          </button>
        </div>

        {configuredProviders.length > 0 && selectedModel ? (
          <div className="flex flex-wrap items-center gap-1.5">
            <label htmlFor="tutor-model-provider" className="sr-only">
              {t.tutor.modelProviderLabel}
            </label>
            <select
              id="tutor-model-provider"
              value={selectedModel.provider}
              onChange={(e) => {
                const nextProvider = e.target.value as AiProvider;
                const nextDefaultModel = AI_MODEL_SUGGESTIONS[nextProvider]?.[0] ?? '';
                onModelChange({ provider: nextProvider, model: nextDefaultModel });
              }}
              className="rounded-full border border-border bg-surface px-2.5 py-1 text-[11.5px] text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {configuredProviders.map((p) => (
                <option key={p} value={p} className="bg-surface text-ink">
                  {t.settings.ai.providers[p]}
                </option>
              ))}
            </select>

            <label htmlFor="tutor-model-name" className="sr-only">
              {t.tutor.modelNameLabel}
            </label>
            <input
              id="tutor-model-name"
              type="text"
              list={datalistId}
              autoComplete="off"
              spellCheck={false}
              value={selectedModel.model}
              onChange={(e) => onModelChange({ ...selectedModel, model: e.target.value })}
              placeholder={t.tutor.modelNamePlaceholder}
              className="w-44 rounded-full border border-border bg-surface px-2.5 py-1 font-mono text-[11.5px] text-ink placeholder:font-sans placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            />
            <datalist id={datalistId}>
              {suggestions.map((s) => (
                <option key={s} value={s} />
              ))}
            </datalist>
          </div>
        ) : null}
      </div>
    </form>
  );
}
