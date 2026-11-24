import { AlertCircle, ArrowLeft, Cpu } from 'lucide-react';
import { type FormEvent, useEffect, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Badge } from '@/components/ui/badge';
import { useMachines } from '@/features/machines/hooks/useMachines';
import { useLanguage } from '@/lib/i18n';
import {
  describeVerdict,
  formatBytes,
  formatCount,
  formatFitVerdictSummary,
  formatParameters,
  formatTokensPerSecond,
} from '../format';
import { useModelDownload } from '../hooks/useModelDownload';
import { useModelInspector } from '../hooks/useModelInspector';
import type { KvBits } from '../schemas';
import { QuantizationAnalysisCard } from './QuantizationAnalysisCard';
import { TryOnMachineCard } from './TryOnMachineCard';
import { WeightDownloadBanner } from './WeightDownloadBanner';

const KV_BITS_OPTIONS: KvBits[] = [4, 8, 16, 32];

export function ModelDetailPage() {
  const { org, name } = useParams<{ org: string; name: string }>();
  const modelId = org && name ? `${org}/${name}` : '';
  const { language, t } = useLanguage();

  const inspector = useModelInspector();
  const download = useModelDownload();
  const machinesState = useMachines();
  const [hasContextError, setHasContextError] = useState(false);
  const promptInputRef = useRef<HTMLTextAreaElement>(null);

  const { inspectModel } = inspector;
  const { resetDownload } = download;

  useEffect(() => {
    if (!modelId) {
      return;
    }
    resetDownload();
    void inspectModel({ modelId });
  }, [modelId, resetDownload, inspectModel]);

  const handleSelectWeightFile = (fileName: string) => {
    inspector.setSelectedWeightFile(fileName);
    if (inspector.requirements?.fitStatus !== 'unknown') {
      void inspector.recalculateFit({ weightFile: fileName });
    }
  };

  const handleFitSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (
      !Number.isFinite(inspector.context) ||
      inspector.context < 1 ||
      inspector.context > 10_000_000
    ) {
      setHasContextError(true);
      return;
    }
    setHasContextError(false);
    void inspector.recalculateFit({
      weightFile: inspector.selectedWeightFile,
      context: inspector.context,
      kvBits: inspector.kvBits,
    });
  };

  const handleTryFocus = () => {
    promptInputRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    promptInputRef.current?.focus();
  };

  if (!modelId) {
    return (
      <section className="space-y-4">
        <p className="text-sm text-muted">{t.setup.detail.modelMissing}</p>
        <Link to="/setup" className="text-sm text-accent hover:underline">
          {t.setup.detail.backToModels}
        </Link>
      </section>
    );
  }

  const reqs = inspector.requirements;
  const isFitUnknown = reqs?.fitStatus === 'unknown';

  return (
    <section className="space-y-6">
      <header className="space-y-2">
        <Link
          to="/setup"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-muted transition-colors hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{t.setup.detail.backToModels}</span>
        </Link>

        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 translate="no" className="text-balance text-2xl font-semibold tracking-tight text-ink">
              {org} / {name}
            </h1>
            <p className="mt-1 flex flex-wrap items-center gap-x-2 text-[12.5px] text-muted">
              <span>
                {reqs?.totalParameters
                  ? `${formatParameters(reqs.totalParameters, language, t)} ${t.setup.detail.paramsSuffix}`
                  : t.setup.detail.hubSource}
              </span>
              {reqs?.license ? (
                <span>
                  · {t.setup.detail.licensePrefix} {reqs.license}
                </span>
              ) : null}
              {reqs?.maxPositionEmbeddings ? (
                <span>
                  · {t.setup.detail.maxContextPrefix}{' '}
                  {formatCount(reqs.maxPositionEmbeddings, language)}
                </span>
              ) : null}
            </p>
          </div>
        </div>
      </header>

      <WeightDownloadBanner
        modelId={modelId}
        isGated={inspector.selectedModelGated}
        requirementsStatus={inspector.requirementsStatus}
        requirements={reqs}
        selectedWeightFile={inspector.selectedWeightFile}
        downloadPhase={download.phase}
        downloadStatus={download.status}
        downloadProgress={download.progress}
        downloadBytesPerSecond={download.bytesPerSecond}
        downloadEtaSeconds={download.etaSeconds}
        downloadMessage={download.message}
        downloadLogs={download.logs}
        downloadError={download.errorMessage}
        gatedTokenMissing={download.gatedTokenMissing}
        downloadResult={download.downloadResult}
        isCancelling={download.isCancelling}
        onStartDownload={(request) =>
          download.startDownload(request, { isGated: inspector.selectedModelGated })
        }
        onCancelDownload={download.cancelDownload}
        onTryOnMachineClick={handleTryFocus}
      />

      {inspector.requirementsStatus === 'loading' ? (
        <div className="rounded-panel border border-border bg-surface p-6 text-sm text-muted">
          {t.setup.detail.readingRequirements}
        </div>
      ) : null}

      {inspector.requirementsStatus === 'error' ? (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-panel border border-bannerErrorBorder bg-bannerErrorBg p-5 text-sm text-bannerErrorTitle"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
          <span>{inspector.requirementsError ?? t.setup.detail.requirementsErrorFallback}</span>
        </div>
      ) : null}

      {inspector.requirementsStatus === 'ready' && reqs ? (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="lg:col-span-7">
            <QuantizationAnalysisCard
              weightFiles={reqs.weightFiles}
              selectedWeightFile={inspector.selectedWeightFile}
              onSelectWeightFile={handleSelectWeightFile}
            />
          </div>

          <div className="space-y-6 lg:col-span-5">
            <section
              aria-labelledby="hw-compat-heading"
              className="space-y-4 rounded-panel border border-border bg-surface p-5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 id="hw-compat-heading" className="text-[15px] font-semibold text-ink">
                    {t.setup.detail.hwCompatHeading}
                  </h2>
                  <p className="mt-0.5 text-[12px] text-muted">
                    {reqs.numHiddenLayers !== null && reqs.numKeyValueHeads !== null
                      ? `${reqs.numHiddenLayers} ${t.setup.detail.layersUnit} · ${reqs.numKeyValueHeads} ${t.setup.detail.kvHeadsUnit} · ${t.setup.detail.headDimPrefix} ${reqs.headDim ?? t.common.notAvailableShort}`
                      : t.setup.detail.archUnavailable}
                  </p>
                </div>
                {inspector.fitEstimate ? (
                  <Badge variant={describeVerdict(inspector.fitEstimate.verdict, t).variant}>
                    {describeVerdict(inspector.fitEstimate.verdict, t).label}
                  </Badge>
                ) : null}
              </div>

              {isFitUnknown ? (
                <div
                  role="status"
                  className="flex items-start gap-2 rounded-field border border-bannerWarnBorder bg-bannerWarnBg p-3.5 text-xs text-bannerWarnTitle"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-warn" aria-hidden="true" />
                  <span>{t.setup.detail.fitUnknownNotice}</span>
                </div>
              ) : (
                <>
                  <form onSubmit={handleFitSubmit} className="grid grid-cols-3 items-end gap-2">
                    <div>
                      <label
                        htmlFor="detail-context"
                        className="block text-[11px] font-medium text-muted"
                      >
                        {t.setup.detail.contextLabel}
                      </label>
                      <input
                        id="detail-context"
                        type="number"
                        inputMode="numeric"
                        min={1}
                        max={10000000}
                        value={inspector.context}
                        onChange={(event) => {
                          const parsed = Number.parseInt(event.target.value, 10);
                          inspector.setContext(Number.isFinite(parsed) ? parsed : 0);
                        }}
                        className="mt-1 w-full rounded-control border border-border bg-page px-2.5 py-1.5 font-mono text-xs tabular-nums text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/30"
                      />
                    </div>
                    <div>
                      <label
                        htmlFor="detail-kv-bits"
                        className="block text-[11px] font-medium text-muted"
                      >
                        {t.setup.detail.kvBitsLabel}
                      </label>
                      <select
                        id="detail-kv-bits"
                        value={inspector.kvBits}
                        onChange={(event) =>
                          inspector.setKvBits(Number(event.target.value) as KvBits)
                        }
                        className="mt-1 w-full rounded-control border border-border bg-page px-2.5 py-1.5 font-mono text-xs tabular-nums text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/30"
                      >
                        {KV_BITS_OPTIONS.map((bits) => (
                          <option key={bits} value={bits}>
                            {bits} {t.setup.bitUnit}
                          </option>
                        ))}
                      </select>
                    </div>
                    <button
                      type="submit"
                      className="rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                    >
                      {t.setup.detail.recalculate}
                    </button>
                  </form>

                  {hasContextError ? (
                    <p className="text-xs text-danger">{t.setup.contextRangeError}</p>
                  ) : null}

                  {inspector.fitStatus === 'loading' ? (
                    <p className="text-xs text-muted">{t.setup.detail.calculatingFit}</p>
                  ) : null}

                  {inspector.fitStatus === 'error' && inspector.fitError ? (
                    <p role="alert" className="text-xs text-danger">
                      {inspector.fitError}
                    </p>
                  ) : null}

                  {inspector.fitEstimate ? (
                    <div className="space-y-3 rounded-field border border-border bg-page p-3.5">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <span className="font-mono font-semibold tabular-nums text-ink">
                          {formatFitVerdictSummary(inspector.fitEstimate, t)}
                        </span>
                        <span className="font-mono tabular-nums text-accent">
                          {formatTokensPerSecond(
                            inspector.fitEstimate.tokensPerSecond,
                            language,
                            t,
                          )}{' '}
                          {t.setup.estimatedParen}
                        </span>
                      </div>

                      {inspector.fitEstimate.reason ? (
                        <p className="text-xs text-warn">{inspector.fitEstimate.reason}</p>
                      ) : null}

                      <dl className="grid grid-cols-2 gap-2 text-xs">
                        <div>
                          <dt className="text-[11px] text-muted">
                            {t.setup.detail.totalRequiredEstimated}
                          </dt>
                          <dd className="font-mono font-semibold tabular-nums text-ink">
                            {formatBytes(inspector.fitEstimate.requiredBytes, language, t)}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-[11px] text-muted">
                            {t.setup.detail.gpuLayersEstimated}
                          </dt>
                          <dd className="font-mono font-semibold tabular-nums text-ink">
                            {inspector.fitEstimate.gpuLayers} / {inspector.fitEstimate.totalLayers}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-[11px] text-muted">
                            {t.setup.detail.weightsEstimated}
                          </dt>
                          <dd className="font-mono tabular-nums text-ink">
                            {formatBytes(inspector.fitEstimate.weightBytes, language, t)}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-[11px] text-muted">
                            {t.setup.detail.kvCacheEstimated}
                          </dt>
                          <dd className="font-mono tabular-nums text-ink">
                            {formatBytes(inspector.fitEstimate.kvCacheBytes, language, t)}
                          </dd>
                        </div>
                      </dl>
                    </div>
                  ) : null}
                </>
              )}

              {machinesState.machines.length > 0 ? (
                <div className="space-y-2 border-t border-border pt-3">
                  <p className="text-[11.5px] font-medium text-muted">
                    {t.setup.detail.availableHardware}
                  </p>
                  <ul className="space-y-1.5">
                    {machinesState.machines.map((machine) => (
                      <li
                        key={machine.id}
                        className="flex items-center justify-between gap-2 rounded-control border border-border bg-page px-3 py-2 text-xs"
                      >
                        <span className="flex items-center gap-2 text-ink">
                          <Cpu className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
                          <span translate="no">{machine.name}</span>
                        </span>
                        <span className="font-mono tabular-nums text-muted">
                          {machine.hardware.gpus[0]?.name ??
                            `${machine.hardware.cpuCount} ${t.setup.detail.cpuCoresLabel} · ${formatBytes(machine.hardware.ramTotalBytes, language, t)}`}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </section>

            <TryOnMachineCard
              modelId={modelId}
              fitEstimate={inspector.fitEstimate}
              promptInputRef={promptInputRef}
            />
          </div>
        </div>
      ) : null}
    </section>
  );
}
