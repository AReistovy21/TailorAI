import { AlertCircle, Cpu, RefreshCw } from 'lucide-react';
import { useCallback, useState } from 'react';
import { Link } from 'react-router-dom';
import { useChatSetup } from '../hooks/useChatSetup';
import { useGenerationStream } from '../hooks/useGenerationStream';
import type { PromptFormValues } from '../schemas';
import { ChatConfigPanel } from './ChatConfigPanel';
import { ChatStreamPanel } from './ChatStreamPanel';

export function FirstAnswerPage() {
  const setup = useChatSetup();
  const stream = useGenerationStream();
  const [modelNameError, setModelNameError] = useState<string | null>(null);

  const isGenerating = stream.phase === 'starting' || stream.phase === 'streaming';

  const handleModelNameChange = useCallback(
    (value: string) => {
      setup.setModelName(value);
      if (modelNameError) {
        setModelNameError(null);
      }
    },
    [setup, modelNameError],
  );

  const handleSelectEngine = useCallback(
    (name: string) => {
      setup.setSelectedEngineName(name);
      setModelNameError(null);
    },
    [setup],
  );

  const handleSubmitPrompt = useCallback(
    async (values: PromptFormValues) => {
      if (!setup.selectedEngineName) {
        return;
      }

      if (setup.isSelfServedEngine) {
        setModelNameError(null);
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
        const trimmedName = setup.modelName.trim();
        if (trimmedName.length === 0) {
          setModelNameError('Inserisci il nome del modello servito.');
          return;
        }
        setModelNameError(null);
        await stream.start({
          engine: setup.selectedEngineName,
          modelName: trimmedName,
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
    },
    [setup, stream],
  );

  const hasEngines = setup.engines.length > 0;
  const canGenerate =
    hasEngines && (setup.isServerEngine || setup.selectedModelFile.length > 0);

  return (
    <section className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-balance text-2xl font-semibold tracking-tight text-[#F8FAFC]">
            Prima risposta
          </h1>
          <p className="mt-1 text-sm text-[#94A3B8]">
            Seleziona motore e modello, invia un prompt in streaming e confronta la velocità misurata con quella stimata.
          </p>
        </div>
        <button
          type="button"
          disabled={isGenerating || setup.loadStatus === 'loading'}
          onClick={() => void setup.reload()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-borderSubtle bg-elevated px-3 py-2 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright disabled:opacity-50"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Aggiorna</span>
        </button>
      </header>

      {setup.loadStatus === 'loading' ? (
        <div className="rounded-2xl border border-borderSubtle bg-surface p-6 text-sm text-[#94A3B8]">
          Caricamento configurazione…
        </div>
      ) : null}

      {setup.loadStatus === 'error' ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-statusDanger/40 bg-statusDanger/10 p-6 text-sm text-statusDanger"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{setup.loadError ?? 'Impossibile caricare la configurazione.'}</span>
          </div>
          <button
            type="button"
            onClick={() => void setup.reload()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-borderSubtle bg-elevated px-3 py-1.5 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Riprova</span>
          </button>
        </div>
      ) : null}

      {setup.loadStatus === 'ready' && !hasEngines ? (
        <div className="rounded-2xl border border-borderSubtle bg-surface p-6">
          <div className="flex items-start gap-3">
            <Cpu className="mt-0.5 h-5 w-5 shrink-0 text-primaryBright" aria-hidden="true" />
            <div className="space-y-2">
              <h2 className="text-base font-semibold text-[#F8FAFC]">
                Nessun motore disponibile
              </h2>
              <p className="text-sm text-[#94A3B8]">
                Registra o importa un motore di inferenza prima di generare una risposta.
              </p>
              <Link
                to="/machines"
                className="inline-flex items-center rounded-lg bg-primary px-3.5 py-2 text-xs font-medium text-white transition-colors hover:bg-primaryBright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
              >
                Vai a Macchine
              </Link>
            </div>
          </div>
        </div>
      ) : null}

      {setup.loadStatus === 'ready' && hasEngines ? (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <ChatConfigPanel
              engines={setup.engines}
              installedEngines={setup.installedEngines}
              sessions={setup.sessions}
              downloads={setup.engineDownloads}
              loadedDownloadsCount={setup.downloads.length}
              downloadsTotal={setup.downloadsTotal}
              sessionDownloads={setup.downloads}
              selectedEngineName={setup.selectedEngineName}
              onSelectEngine={handleSelectEngine}
              selectedEngine={setup.selectedEngine}
              isServerEngine={setup.isServerEngine}
              isSelfServedEngine={setup.isSelfServedEngine}
              selectedModelFile={setup.selectedModelFile}
              onSelectModelFile={setup.setSelectedModelFile}
              modelName={setup.modelName}
              onModelNameChange={handleModelNameChange}
              modelNameError={modelNameError}
              fitStatus={setup.fitStatus}
              fitEstimate={setup.fitEstimate}
              fitError={setup.fitError}
              sessionActionPending={setup.sessionActionPending}
              sessionError={setup.sessionError}
              onStopSession={setup.stopSession}
              onStartSession={setup.startSession}
              isGenerating={isGenerating}
            />
          </div>

          <div className="lg:col-span-7">
            <ChatStreamPanel
              phase={stream.phase}
              jobStatus={stream.jobStatus}
              progress={stream.progress}
              statusMessage={stream.statusMessage}
              replyText={stream.replyText}
              measurement={stream.measurement}
              estimatedTokensPerSecond={setup.fitEstimate?.tokensPerSecond ?? null}
              isServerEngine={setup.isServerEngine}
              errorMessage={stream.errorMessage}
              validationErrors={stream.validationErrors}
              isCancelling={stream.isCancelling}
              canGenerate={canGenerate}
              onContextChange={setup.setFitContext}
              onSubmitPrompt={handleSubmitPrompt}
              onCancelGeneration={stream.cancel}
            />
          </div>
        </div>
      ) : null}
    </section>
  );
}
