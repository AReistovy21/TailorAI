import {
  AlertCircle,
  AlertTriangle,
  Check,
  ChevronDown,
  Copy,
  Info,
  KeyRound,
  RefreshCw,
} from 'lucide-react';
import { Fragment, useCallback, useState } from 'react';
import { useLanguage } from '@/lib/i18n';
import type { TranslationDictionary } from '@/lib/i18n/it';
import {
  formatCostSoFar,
  formatHourlyCost,
  formatNetworkMbps,
  formatNumberValue,
  formatSshCommand,
  formatUptime,
} from '../format';
import type {
  ProviderActionError,
  ProviderInstancesState,
} from '../hooks/useCloudProviders';
import type { ProviderRead, RemoteInstanceRead, RemoteInstanceStatus } from '../schemas';

export interface ProviderInstancesPanelProps {
  provider: ProviderRead;
  instancesState: ProviderInstancesState;
  pendingInstanceActions: Record<string, 'starting' | 'stopping'>;
  isDisconnecting: boolean;
  onRefresh: () => void;
  onReplaceKeys: () => void;
  onRequestDisconnect: () => void;
  onStartInstance: (instanceId: string) => void;
  onStopInstance: (instanceId: string) => void;
  onRequestEndSandbox: (instance: RemoteInstanceRead) => void;
}

function getStatusPillStyle(status: RemoteInstanceStatus): {
  pillClass: string;
  dotClass: string;
} {
  switch (status) {
    case 'running':
      return {
        pillClass: 'border-ok/30 bg-ok/10 text-ok',
        dotClass: 'bg-ok',
      };
    case 'starting':
      return {
        pillClass: 'border-accent/30 bg-accent/10 text-accent',
        dotClass: 'bg-accent',
      };
    case 'error':
      return {
        pillClass: 'border-danger/30 bg-danger/10 text-danger',
        dotClass: 'bg-danger',
      };
    case 'stopped':
      return {
        pillClass: 'border-border bg-raised text-muted',
        dotClass: 'bg-muted',
      };
  }
}

function resolveInstanceErrorCopy(
  err: ProviderActionError,
  t: TranslationDictionary,
): { title: string; helper?: string; showReconnect: boolean } {
  switch (err.kind) {
    case 'invalid_provider_credentials':
      return {
        title: t.providers.errors.invalidCredentialsTitle,
        helper: t.providers.errors.invalidCredentialsHelper,
        showReconnect: true,
      };
    case 'provider_not_connected':
      return {
        title: t.providers.errors.providerNotConnected,
        showReconnect: true,
      };
    case 'provider_unavailable':
      return { title: t.providers.errors.providerUnavailable, showReconnect: false };
    case 'instance_not_found':
      return { title: t.providers.errors.instanceNotFound, showReconnect: false };
    case 'operation_not_supported':
      return { title: t.providers.errors.operationNotSupported, showReconnect: false };
    case 'provider_not_found':
      return { title: t.providers.errors.providerNotFound, showReconnect: false };
    case 'forbidden':
      return { title: t.providers.errors.forbidden, showReconnect: false };
    case 'csrf_invalid':
      return { title: t.errors.codes.csrf_invalid, showReconnect: false };
    default:
      return { title: t.providers.errors.genericError, showReconnect: false };
  }
}

function InstanceDetailRow({
  instance,
  onCopy,
  copiedKey,
}: {
  instance: RemoteInstanceRead;
  onCopy: (key: string, text: string) => void;
  copiedKey: string | null;
}) {
  const { language, t } = useLanguage();
  const sshCmd = formatSshCommand(instance.sshHost);
  const netLabel = formatNetworkMbps(instance.networkMbps);

  const systemParts: string[] = [];
  if (instance.ramGb !== null) {
    systemParts.push(`${formatNumberValue(instance.ramGb, language)} ${t.providers.detail.ramUnit}`);
  }
  if (instance.vcpuCount !== null) {
    systemParts.push(`${instance.vcpuCount} ${t.providers.detail.vcpuUnit}`);
  }

  const regionParts: string[] = [];
  if (instance.region !== null) {
    regionParts.push(instance.region);
  }
  if (netLabel !== null) {
    regionParts.push(`${netLabel} ${t.providers.detail.downSuffix}`);
  }

  const hasAnyDetail =
    systemParts.length > 0 ||
    instance.cudaVersion !== null ||
    regionParts.length > 0 ||
    sshCmd !== null;

  const sshCopyKey = `ssh-cmd:${instance.instanceId}`;

  return (
    <tr className="border-t border-white/10 bg-page/45">
      <td colSpan={6} className="px-4 py-4">
        {!hasAnyDetail ? (
          <p className="text-xs text-muted">{t.providers.detail.noExtraDetails}</p>
        ) : (
          <div className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-3">
              {systemParts.length > 0 ? (
                <div>
                  <p className="text-[11px] font-medium text-muted">
                    {t.providers.detail.systemLabel}
                  </p>
                  <p className="mt-0.5 font-mono text-xs font-medium tabular-nums text-ink">
                    {systemParts.join(' · ')}
                  </p>
                </div>
              ) : null}

              {instance.cudaVersion !== null ? (
                <div>
                  <p className="text-[11px] font-medium text-muted">CUDA</p>
                  <p translate="no" className="mt-0.5 font-mono text-xs font-medium text-ink">
                    {t.providers.detail.cudaPrefix} {instance.cudaVersion}
                  </p>
                </div>
              ) : null}

              {regionParts.length > 0 ? (
                <div>
                  <p className="text-[11px] font-medium text-muted">
                    {t.providers.detail.regionNetworkLabel}
                  </p>
                  <p translate="no" className="mt-0.5 font-mono text-xs font-medium text-ink">
                    {regionParts.join(' · ')}
                  </p>
                </div>
              ) : null}
            </div>

            {sshCmd !== null ? (
              <div>
                <p className="text-[11px] font-medium text-muted">
                  {t.providers.detail.sshLabel}
                </p>
                <div className="mt-1 flex flex-wrap items-center gap-2">
                  <code
                    translate="no"
                    className="rounded-control border border-border bg-page px-3 py-1.5 font-mono text-xs text-ink"
                  >
                    {sshCmd}
                  </code>
                  <button
                    type="button"
                    onClick={() => onCopy(sshCopyKey, sshCmd)}
                    className="inline-flex h-8 items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  >
                    {copiedKey === sshCopyKey ? (
                      <Check className="h-3.5 w-3.5 text-ok" aria-hidden="true" />
                    ) : (
                      <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    <span>
                      {copiedKey === sshCopyKey
                        ? t.providers.table.copiedButton
                        : t.providers.table.copySshCmdButton}
                    </span>
                  </button>
                </div>
              </div>
            ) : null}
          </div>
        )}
      </td>
    </tr>
  );
}

export function ProviderInstancesPanel({
  provider,
  instancesState,
  pendingInstanceActions,
  isDisconnecting,
  onRefresh,
  onReplaceKeys,
  onRequestDisconnect,
  onStartInstance,
  onStopInstance,
  onRequestEndSandbox,
}: ProviderInstancesPanelProps) {
  const { language, t } = useLanguage();
  const [expandedRows, setExpandedRows] = useState<Record<string, boolean>>({});
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  const handleCopy = useCallback(async (key: string, text: string) => {
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text);
        setCopiedKey(key);
        window.setTimeout(() => {
          setCopiedKey((current) => (current === key ? null : current));
        }, 1800);
      }
    } catch {
      // Clipboard API may be denied in restricted contexts; ignore silently without throwing.
    }
  }, []);

  const toggleRow = (instanceId: string) => {
    setExpandedRows((prev) => ({ ...prev, [instanceId]: !prev[instanceId] }));
  };

  const count = instancesState.items.length;
  const unitLabel = provider.supportsStopStart
    ? count === 1
      ? t.providers.instanceSingular
      : t.providers.instancePlural
    : count === 1
      ? t.providers.sandboxSingular
      : t.providers.sandboxPlural;

  const summaryMode = provider.supportsStopStart
    ? t.providers.summaryStopStartSupported
    : t.providers.summaryEphemeral;

  const summaryText =
    instancesState.status === 'ready'
      ? `${count} ${unitLabel} · ${summaryMode}`
      : summaryMode;

  const errorBanner = instancesState.error
    ? resolveInstanceErrorCopy(instancesState.error, t)
    : null;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 translate="no" className="text-base font-semibold text-ink">
            {provider.displayName}
          </h3>
          <p className="mt-0.5 text-xs text-muted">{summaryText}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={instancesState.status === 'loading'}
            onClick={onRefresh}
            className="inline-flex h-8 items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.providers.refreshButton}</span>
          </button>
          <button
            type="button"
            onClick={onReplaceKeys}
            className="inline-flex h-8 items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <KeyRound className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.providers.replaceKeysButton}</span>
          </button>
          <button
            type="button"
            disabled={isDisconnecting}
            onClick={onRequestDisconnect}
            className="inline-flex h-8 items-center justify-center rounded-control border border-bannerErrorBorder bg-bannerErrorBg px-3 text-xs font-medium text-bannerErrorTitle transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            {isDisconnecting ? t.providers.disconnectingButton : t.providers.disconnectButton}
          </button>
        </div>
      </div>

      {provider.supportsStopStart ? (
        <div className="flex items-start gap-2.5 rounded-field border border-bannerWarnBorder bg-bannerWarnBg/80 px-4 py-3 text-xs">
          <AlertTriangle
            className="mt-0.5 h-4 w-4 shrink-0 text-warn"
            aria-hidden="true"
          />
          <p className="leading-relaxed text-bannerWarnTitle">
            <span className="font-semibold">{t.providers.costNoticeTitle}</span>{' '}
            <span className="text-bannerWarnTitle/85">
              {t.providers.costNoticeText.replace('{provider}', provider.displayName)}
            </span>
          </p>
        </div>
      ) : (
        <div className="flex items-start gap-2.5 rounded-field border border-accent/30 bg-accent/10 px-4 py-3 text-xs">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
          <div className="space-y-0.5">
            <p className="font-semibold text-accent">{t.providers.modalNoticeTitle}</p>
            <p className="leading-relaxed text-ink/80">{t.providers.modalNoticeText}</p>
          </div>
        </div>
      )}

      {errorBanner ? (
        <div
          role="alert"
          aria-live="polite"
          className="flex flex-wrap items-center justify-between gap-3 rounded-field border border-bannerErrorBorder bg-bannerErrorBg px-4 py-3 text-xs text-bannerErrorTitle"
        >
          <div className="flex items-start gap-2.5">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <div>
              <p className="font-semibold">{errorBanner.title}</p>
              {errorBanner.helper ? (
                <p className="mt-0.5 text-muted">{errorBanner.helper}</p>
              ) : null}
            </div>
          </div>
          {errorBanner.showReconnect ? (
            <button
              type="button"
              onClick={onReplaceKeys}
              className="inline-flex h-8 items-center justify-center rounded-control border border-borderRaised bg-raised px-3 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {t.providers.errors.connectAgainButton}
            </button>
          ) : null}
        </div>
      ) : null}

      {instancesState.status === 'loading' && instancesState.items.length === 0 ? (
        <div className="rounded-field border border-white/10 bg-page/50 px-4 py-6 text-sm text-muted">
          {provider.supportsStopStart
            ? t.providers.loadingInstances
            : t.providers.loadingSandboxes}
        </div>
      ) : null}

      {instancesState.status === 'ready' && instancesState.items.length === 0 ? (
        <div className="rounded-field border border-white/10 bg-page/50 px-4 py-6 text-sm text-muted">
          {provider.supportsStopStart ? t.providers.emptyInstances : t.providers.emptySandboxes}
        </div>
      ) : null}

      {instancesState.items.length > 0 ? (
        <div className="overflow-x-auto rounded-field border border-white/10 bg-page/40">
          <table className="w-full min-w-[740px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-white/10 text-[11.5px] font-medium text-muted">
                <th scope="col" className="px-4 py-3 font-medium">
                  {provider.supportsStopStart
                    ? t.providers.table.colInstance
                    : t.providers.table.colSandbox}
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  {t.providers.table.colGpu}
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  {t.providers.table.colDisk}
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  {t.providers.table.colStatus}
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  {t.providers.table.colCost}
                </th>
                <th scope="col" className="px-4 py-3 text-right font-medium">
                  {t.providers.table.colActions}
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/10">
              {instancesState.items.map((instance) => {
                const actionKey = `${provider.id}:${instance.instanceId}`;
                const pendingAction = pendingInstanceActions[actionKey];
                const isRowOpen = Boolean(expandedRows[instance.instanceId]);
                const statusStyle = getStatusPillStyle(instance.status);

                const uptimeLabel = formatUptime(instance.uptimeSeconds, t);
                const costSoFarLabel = formatCostSoFar(
                  instance.uptimeSeconds,
                  instance.hourlyCostUsd,
                  language,
                );
                const hourlyCostLabel = formatHourlyCost(instance.hourlyCostUsd, language, t);

                const gpuHeadline =
                  instance.gpuName !== null
                    ? `${instance.gpuCount !== null ? `${instance.gpuCount}× ` : ''}${instance.gpuName}`
                    : null;
                const vramLabel =
                  instance.vramGb !== null
                    ? `${formatNumberValue(instance.vramGb, language)} ${t.providers.table.vramUnit}`
                    : null;

                const diskUsedLabel =
                  instance.diskUsedGb !== null
                    ? formatNumberValue(instance.diskUsedGb, language)
                    : null;
                const diskTotalLabel =
                  instance.diskGb !== null ? formatNumberValue(instance.diskGb, language) : null;
                const diskPercent =
                  instance.diskUsedGb !== null &&
                  instance.diskGb !== null &&
                  instance.diskGb > 0
                    ? Math.min(100, Math.round((instance.diskUsedGb / instance.diskGb) * 100))
                    : null;

                const sshHostCopyKey = `ssh-host:${instance.instanceId}`;

                return (
                  <Fragment key={instance.instanceId}>
                    <tr className="align-top transition-colors hover:bg-white/[0.02]">
                      <td className="px-4 py-3.5">
                        <p translate="no" className="text-[13px] font-semibold text-ink">
                          {instance.name}
                        </p>
                        {instance.sshHost ? (
                          <div className="mt-1 inline-flex items-center gap-1.5 rounded-control border border-white/10 bg-page/70 px-2 py-0.5">
                            <span translate="no" className="font-mono text-[11px] text-muted">
                              {instance.sshHost}
                            </span>
                            <button
                              type="button"
                              aria-label={`${t.providers.table.copySshHostAria} ${instance.name}`}
                              onClick={() => void handleCopy(sshHostCopyKey, instance.sshHost!)}
                              className="rounded p-0.5 text-muted transition-colors hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                            >
                              {copiedKey === sshHostCopyKey ? (
                                <Check className="h-3 w-3 text-ok" aria-hidden="true" />
                              ) : (
                                <Copy className="h-3 w-3" aria-hidden="true" />
                              )}
                            </button>
                          </div>
                        ) : (
                          <p className="mt-1 text-[11px] text-faint">
                            {t.providers.table.noSshHost}
                          </p>
                        )}
                        {uptimeLabel !== null && costSoFarLabel !== null ? (
                          <p className="mt-1 font-mono text-[11px] tabular-nums text-warn">
                            {uptimeLabel} · ~{costSoFarLabel} {t.providers.table.soFarSuffix}
                          </p>
                        ) : null}
                      </td>

                      <td className="px-4 py-3.5">
                        {gpuHeadline === null && vramLabel === null ? (
                          <span className="text-muted">—</span>
                        ) : (
                          <div>
                            <p translate="no" className="font-medium text-ink">
                              {gpuHeadline ?? '—'}
                            </p>
                            <p className="mt-0.5 font-mono text-[11px] tabular-nums text-muted">
                              {vramLabel ?? '—'}
                            </p>
                          </div>
                        )}
                      </td>

                      <td className="px-4 py-3.5">
                        {diskUsedLabel !== null && diskTotalLabel !== null ? (
                          <div className="w-28 space-y-1.5">
                            <p className="font-mono text-xs tabular-nums text-ink">
                              {diskUsedLabel} / {diskTotalLabel} GB
                            </p>
                            {diskPercent !== null ? (
                              <div className="h-1.5 w-full overflow-hidden rounded-full bg-raised">
                                <div
                                  className={`h-full rounded-full ${
                                    diskPercent >= 70 ? 'bg-warn' : 'bg-accent'
                                  }`}
                                  style={{ width: `${diskPercent}%` }}
                                />
                              </div>
                            ) : null}
                          </div>
                        ) : diskTotalLabel !== null ? (
                          <span className="font-mono text-xs tabular-nums text-ink">
                            {diskTotalLabel} GB
                          </span>
                        ) : diskUsedLabel !== null ? (
                          <span className="font-mono text-xs tabular-nums text-ink">
                            {diskUsedLabel} GB {t.providers.table.diskUsedSuffix}
                          </span>
                        ) : (
                          <span className="text-muted">—</span>
                        )}
                      </td>

                      <td className="px-4 py-3.5">
                        <span
                          className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${statusStyle.pillClass}`}
                        >
                          <span
                            className={`h-1.5 w-1.5 rounded-full ${statusStyle.dotClass}`}
                            aria-hidden="true"
                          />
                          <span>{t.providers.table.status[instance.status]}</span>
                        </span>
                      </td>

                      <td className="px-4 py-3.5 font-mono text-xs font-semibold tabular-nums text-ink">
                        {hourlyCostLabel ?? '—'}
                      </td>

                      <td className="px-4 py-3.5">
                        <div className="flex items-center justify-end gap-2">
                          {provider.supportsStopStart ? (
                            <>
                              <button
                                type="button"
                                disabled={
                                  Boolean(pendingAction) ||
                                  instance.status === 'running' ||
                                  instance.status === 'starting'
                                }
                                onClick={() => onStartInstance(instance.instanceId)}
                                className="inline-flex h-8 items-center justify-center rounded-control bg-accent px-3 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-40"
                              >
                                {pendingAction === 'starting'
                                  ? t.providers.table.startingButton
                                  : t.providers.table.startButton}
                              </button>
                              <button
                                type="button"
                                disabled={Boolean(pendingAction) || instance.status === 'stopped'}
                                onClick={() => onStopInstance(instance.instanceId)}
                                className="inline-flex h-8 items-center justify-center rounded-control border border-bannerErrorBorder bg-bannerErrorBg px-3 text-xs font-medium text-bannerErrorTitle transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-40"
                              >
                                {pendingAction === 'stopping'
                                  ? t.providers.table.stoppingButton
                                  : t.providers.table.stopButton}
                              </button>
                            </>
                          ) : (
                            <button
                              type="button"
                              disabled={Boolean(pendingAction) || instance.status === 'stopped'}
                              onClick={() => onRequestEndSandbox(instance)}
                              className="inline-flex h-8 items-center justify-center rounded-control border border-bannerErrorBorder bg-bannerErrorBg px-3 text-xs font-medium text-bannerErrorTitle transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-40"
                            >
                              {pendingAction === 'stopping'
                                ? t.providers.table.endingSandboxButton
                                : t.providers.table.endSandboxButton}
                            </button>
                          )}

                          <button
                            type="button"
                            aria-expanded={isRowOpen}
                            aria-label={`${t.providers.table.detailsToggleAria} ${instance.name}`}
                            onClick={() => toggleRow(instance.instanceId)}
                            className="inline-flex h-8 w-8 items-center justify-center rounded-control border border-borderRaised bg-raised text-muted transition-colors hover:border-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                          >
                            <ChevronDown
                              className={`h-4 w-4 transition-transform motion-reduce:transition-none ${
                                isRowOpen ? 'rotate-180' : ''
                              }`}
                              aria-hidden="true"
                            />
                          </button>
                        </div>
                      </td>
                    </tr>

                    {isRowOpen ? (
                      <InstanceDetailRow
                        instance={instance}
                        onCopy={(key, text) => void handleCopy(key, text)}
                        copiedKey={copiedKey}
                      />
                    ) : null}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
}
