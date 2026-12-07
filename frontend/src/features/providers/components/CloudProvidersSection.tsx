import { AlertCircle, CheckCircle2, ChevronDown, Plus, RefreshCw, X } from 'lucide-react';
import { useEffect, useState, type PointerEvent } from 'react';
import { useColabGpu } from '@/features/machines/hooks/useColabGpu';
import { useColabOAuth } from '@/features/machines/hooks/useColabOAuth';
import { useColabSpecs } from '@/features/machines/hooks/useColabSpecs';
import { useT } from '@/lib/i18n';
import {
  type ProviderInstancesState,
  useCloudProviders,
} from '../hooks/useCloudProviders';
import type { ProviderRead, RemoteInstanceRead } from '../schemas';
import { ColabProviderPanel } from './ColabProviderPanel';
import { ConfirmActionDialog } from './ConfirmActionDialog';
import { ProviderConnectForm } from './ProviderConnectForm';
import { ProviderInstancesPanel } from './ProviderInstancesPanel';

const PROVIDER_BADGE_STYLES: Record<string, { bg: string; letter: string }> = {
  runpod: { bg: 'bg-[#7C3AED]', letter: 'R' },
  vastai: { bg: 'bg-[#22C55E]', letter: 'V' },
  modal: { bg: 'bg-[#10B981]', letter: 'M' },
};

const EMPTY_INSTANCES_STATE: ProviderInstancesState = {
  status: 'idle',
  items: [],
  error: null,
};

function getProviderBadge(provider: ProviderRead): { bg: string; letter: string } {
  const known = PROVIDER_BADGE_STYLES[provider.id];
  if (known) {
    return known;
  }
  const initial = provider.displayName.trim().charAt(0).toUpperCase() || 'P';
  return { bg: 'bg-brand', letter: initial };
}

function handleTilePointerMove(event: PointerEvent<HTMLButtonElement>) {
  const target = event.currentTarget;
  const rect = target.getBoundingClientRect();
  if (rect.width > 0) {
    const percent = Math.max(10, Math.min(90, ((event.clientX - rect.left) / rect.width) * 100));
    target.style.setProperty('--spot-x', `${percent.toFixed(1)}%`);
  }
}

export function CloudProvidersSection() {
  const t = useT();
  const {
    providers,
    loadStatus,
    loadError,
    expandedProviderId,
    replacingProviderId,
    instancesByProvider,
    pendingInstanceActions,
    isDisconnecting,
    reloadProviders,
    toggleProvider,
    closePanel,
    startReplacingKeys,
    cancelReplacingKeys,
    saveCredentials,
    disconnectProvider,
    refreshInstances,
    startInstance,
    stopInstance,
  } = useCloudProviders();

  const colabOAuth = useColabOAuth();
  const colabSpecs = useColabSpecs({
    enabled: colabOAuth.status === 'connected',
    onNotConnected: colabOAuth.markNotConnected,
  });
  const colabGpu = useColabGpu(colabSpecs.eligibleGpus, colabSpecs.status === 'ready');

  const [isColabOpen, setIsColabOpen] = useState(false);
  const [confirmColabDisconnect, setConfirmColabDisconnect] = useState(false);
  const [disconnectTarget, setDisconnectTarget] = useState<ProviderRead | null>(null);
  const [endSandboxTarget, setEndSandboxTarget] = useState<{
    provider: ProviderRead;
    instance: RemoteInstanceRead;
  } | null>(null);

  useEffect(() => {
    if (colabOAuth.toast !== null) {
      closePanel();
      setIsColabOpen(true);
    }
  }, [colabOAuth.toast, closePanel]);

  const expandedProvider =
    providers.find((item) => item.id === expandedProviderId) ?? null;

  const isShowingForm =
    expandedProvider !== null &&
    (!expandedProvider.isConnected || replacingProviderId === expandedProvider.id);

  const handleToggleColab = () => {
    if (isColabOpen) {
      setIsColabOpen(false);
      return;
    }
    closePanel();
    setIsColabOpen(true);
  };

  const handleConfirmColabDisconnect = async () => {
    await colabOAuth.disconnect();
    setConfirmColabDisconnect(false);
  };

  let colabStatusText: string;
  let colabDotClass = 'bg-faint';
  if (colabOAuth.status === 'loading') {
    colabStatusText = t.machines.colab.tileStatusCheckingOAuth;
  } else if (colabOAuth.status === 'not_connected') {
    colabStatusText = t.machines.colab.statusNotConnected;
  } else if (colabOAuth.status === 'not_configured') {
    colabStatusText = t.machines.colab.statusNotConfigured;
    colabDotClass = 'bg-warn';
  } else if (colabOAuth.status === 'error') {
    colabStatusText = t.machines.colab.tileStatusError;
    colabDotClass = 'bg-danger';
  } else if (colabSpecs.status === 'ready') {
    colabStatusText =
      colabGpu.selectedChoice === 'CPU'
        ? t.machines.colab.tileStatusWorkingCpu
        : t.machines.colab.tileStatusWorkingGpu.replace('{gpu}', colabGpu.selectedChoice);
    colabDotClass = 'bg-ok';
  } else if (colabSpecs.status === 'unreachable' || colabSpecs.status === 'error') {
    colabStatusText = t.machines.colab.tileStatusUnreachable;
    colabDotClass = 'bg-warn';
  } else {
    colabStatusText = t.machines.colab.tileStatusChecking;
    colabDotClass = 'bg-accent';
  }

  const handleConfirmDisconnect = async () => {
    if (!disconnectTarget) {
      return;
    }
    const result = await disconnectProvider(disconnectTarget.id);
    if (result.ok) {
      setDisconnectTarget(null);
    }
  };

  const handleConfirmEndSandbox = async () => {
    if (!endSandboxTarget) {
      return;
    }
    const { provider, instance } = endSandboxTarget;
    setEndSandboxTarget(null);
    await stopInstance(provider.id, instance.instanceId);
  };

  return (
    <section
      aria-labelledby="cloud-providers-heading"
      className="relative overflow-hidden rounded-panel p-5 sm:p-6"
    >
      {/* Ambient blurred colour blobs so glass tiles and panel stay translucent over colour */}
      <div className="provider-glass-blobs" aria-hidden="true">
        <div className="provider-glass-blob -left-10 top-6 h-64 w-64 bg-glowSky opacity-30" />
        <div className="provider-glass-blob left-[26%] top-20 h-72 w-72 bg-glowIndigo opacity-35" />
        <div className="provider-glass-blob left-[52%] top-0 h-64 w-64 bg-glowEmerald opacity-30" />
        <div className="provider-glass-blob -right-10 top-16 h-72 w-72 bg-glowRose opacity-25" />
      </div>

      <div className="relative z-10 space-y-5">
        <header>
          <h2
            id="cloud-providers-heading"
            className="text-balance text-lg font-semibold tracking-tight text-ink"
          >
            {t.providers.title}
          </h2>
          <p className="mt-1 text-sm text-muted">{t.providers.subtitle}</p>
        </header>

        {colabOAuth.toast ? (
          <div
            role="status"
            aria-live="polite"
            className={`flex items-center justify-between gap-3 rounded-field border px-4 py-3 text-sm ${
              colabOAuth.toast === 'connected'
                ? 'border-ok/30 bg-ok/10 text-ok'
                : 'border-bannerErrorBorder bg-bannerErrorBg text-bannerErrorTitle'
            }`}
          >
            <div className="flex items-center gap-2.5">
              {colabOAuth.toast === 'connected' ? (
                <CheckCircle2 className="h-4 w-4 shrink-0 text-ok" aria-hidden="true" />
              ) : (
                <AlertCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
              )}
              <span>
                {colabOAuth.toast === 'connected'
                  ? t.machines.colab.toastConnected
                  : t.machines.colab.toastError}
              </span>
            </div>
            <button
              type="button"
              onClick={colabOAuth.dismissToast}
              aria-label={t.machines.colab.dismissToastAria}
              className="rounded-control p-1 text-current/80 transition-colors hover:bg-white/10 hover:text-current focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        ) : null}

        {loadStatus === 'loading' ? (
          <div className="provider-glass-panel p-5 text-sm text-muted">
            {t.providers.loadingProviders}
          </div>
        ) : null}

        {loadStatus === 'error' ? (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-3 rounded-panel border border-bannerErrorBorder bg-bannerErrorBg p-5 text-sm text-bannerErrorTitle"
          >
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
              <span>
                {loadError?.kind === 'forbidden'
                  ? t.providers.providersForbidden
                  : t.providers.loadProvidersError}
              </span>
            </div>
            <button
              type="button"
              onClick={() => void reloadProviders()}
              className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t.common.retry}</span>
            </button>
          </div>
        ) : null}

        {loadStatus === 'ready' ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {providers.map((provider) => {
              const isExpanded = expandedProviderId === provider.id;
              const badge = getProviderBadge(provider);
              const instancesState = instancesByProvider[provider.id];

              let statusText = provider.isConnected
                ? t.providers.statusConnected
                : t.providers.statusNotConnected;

              if (provider.isConnected && instancesState?.status === 'ready') {
                const count = instancesState.items.length;
                const unit = provider.supportsStopStart
                  ? count === 1
                    ? t.providers.instanceSingular
                    : t.providers.instancePlural
                  : count === 1
                    ? t.providers.sandboxSingular
                    : t.providers.sandboxPlural;
                statusText = `${count} ${unit}`;
              }

              return (
                <button
                  key={provider.id}
                  type="button"
                  aria-expanded={isExpanded}
                  onPointerMove={handleTilePointerMove}
                  onClick={() => {
                    setIsColabOpen(false);
                    toggleProvider(provider);
                  }}
                  className="provider-glass-tile flex items-center justify-between gap-3 px-4 py-4 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <span
                      aria-hidden="true"
                      className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-control text-sm font-bold text-white ${badge.bg}`}
                    >
                      {badge.letter}
                    </span>
                    <div className="min-w-0">
                      <p translate="no" className="truncate text-sm font-semibold text-ink">
                        {provider.displayName}
                      </p>
                      <p className="mt-0.5 flex items-center gap-1.5 text-xs text-muted">
                        <span
                          aria-hidden="true"
                          className={`h-2 w-2 shrink-0 rounded-full ${
                            provider.isConnected ? 'bg-ok' : 'bg-faint'
                          }`}
                        />
                        <span className="truncate">{statusText}</span>
                      </p>
                    </div>
                  </div>
                  <ChevronDown
                    className={`h-4 w-4 shrink-0 text-muted transition-transform motion-reduce:transition-none ${
                      isExpanded ? 'rotate-180 text-ink' : ''
                    }`}
                    aria-hidden="true"
                  />
                </button>
              );
            })}

            <button
              type="button"
              aria-expanded={isColabOpen}
              onPointerMove={handleTilePointerMove}
              onClick={handleToggleColab}
              className="provider-glass-tile flex items-center justify-between gap-3 px-4 py-4 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <div className="flex min-w-0 items-center gap-3">
                <span
                  aria-hidden="true"
                  className="flex h-10 w-10 shrink-0 items-center justify-center rounded-control bg-[#F9AB00] text-sm font-bold text-slate-950"
                >
                  C
                </span>
                <div className="min-w-0">
                  <p translate="no" className="truncate text-sm font-semibold text-ink">
                    {t.machines.colab.title}
                  </p>
                  <p
                    aria-live="polite"
                    className="mt-0.5 flex items-center gap-1.5 text-xs text-muted"
                  >
                    <span
                      aria-hidden="true"
                      className={`h-2 w-2 shrink-0 rounded-full ${colabDotClass}`}
                    />
                    <span className="truncate">{colabStatusText}</span>
                  </p>
                </div>
              </div>
              <ChevronDown
                className={`h-4 w-4 shrink-0 text-muted transition-transform motion-reduce:transition-none ${
                  isColabOpen ? 'rotate-180 text-ink' : ''
                }`}
                aria-hidden="true"
              />
            </button>

            <div className="flex items-center justify-center gap-1.5 rounded-panel border border-white/15 border-dashed bg-white/[0.02] px-4 py-4 text-xs font-medium text-faint">
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t.providers.moreProvidersSoon}</span>
            </div>
          </div>
        ) : null}

        {expandedProvider ? (
          <div className="provider-glass-panel p-5 sm:p-6">
            {isShowingForm ? (
              <ProviderConnectForm
                provider={expandedProvider}
                isReplacing={
                  expandedProvider.isConnected &&
                  replacingProviderId === expandedProvider.id
                }
                onSave={saveCredentials}
                onCancel={() => {
                  if (expandedProvider.isConnected) {
                    cancelReplacingKeys();
                  } else {
                    closePanel();
                  }
                }}
              />
            ) : (
              <ProviderInstancesPanel
                provider={expandedProvider}
                instancesState={
                  instancesByProvider[expandedProvider.id] ?? EMPTY_INSTANCES_STATE
                }
                pendingInstanceActions={pendingInstanceActions}
                isDisconnecting={isDisconnecting}
                onRefresh={() => void refreshInstances(expandedProvider.id)}
                onReplaceKeys={() => startReplacingKeys(expandedProvider.id)}
                onRequestDisconnect={() => setDisconnectTarget(expandedProvider)}
                onStartInstance={(instanceId) =>
                  void startInstance(expandedProvider.id, instanceId)
                }
                onStopInstance={(instanceId) =>
                  void stopInstance(expandedProvider.id, instanceId)
                }
                onRequestEndSandbox={(instance) =>
                  setEndSandboxTarget({ provider: expandedProvider, instance })
                }
              />
            )}
          </div>
        ) : isColabOpen ? (
          <div className="provider-glass-panel p-5 sm:p-6">
            <ColabProviderPanel
              oauthStatus={colabOAuth.status}
              oauthErrorMessage={colabOAuth.errorMessage}
              isStarting={colabOAuth.isStarting}
              isDisconnecting={colabOAuth.isDisconnecting}
              specsStatus={colabSpecs.status}
              eligibleGpus={colabSpecs.eligibleGpus}
              specsErrorMessage={colabSpecs.errorMessage}
              selectedChoice={colabGpu.selectedChoice}
              onSelectChoice={colabGpu.selectChoice}
              onRefreshOAuth={colabOAuth.refresh}
              onRetrySpecs={colabSpecs.refresh}
              onConnect={colabOAuth.connect}
              onRequestDisconnect={() => setConfirmColabDisconnect(true)}
            />
          </div>
        ) : null}
      </div>

      <ConfirmActionDialog
        open={disconnectTarget !== null}
        title={
          disconnectTarget
            ? t.providers.dialogs.disconnectTitle.replace(
                '{provider}',
                disconnectTarget.displayName,
              )
            : ''
        }
        description={t.providers.dialogs.disconnectText}
        confirmLabel={t.providers.disconnectButton}
        pendingLabel={t.providers.disconnectingButton}
        isPending={isDisconnecting}
        onConfirm={() => void handleConfirmDisconnect()}
        onCancel={() => setDisconnectTarget(null)}
      />

      <ConfirmActionDialog
        open={endSandboxTarget !== null}
        title={t.providers.dialogs.endSandboxTitle}
        description={t.providers.dialogs.endSandboxText}
        subject={endSandboxTarget?.instance.name}
        confirmLabel={t.providers.table.endSandboxButton}
        pendingLabel={t.providers.table.endingSandboxButton}
        onConfirm={() => void handleConfirmEndSandbox()}
        onCancel={() => setEndSandboxTarget(null)}
      />

      <ConfirmActionDialog
        open={confirmColabDisconnect}
        title={t.machines.colab.disconnectDialogTitle}
        description={t.machines.colab.disconnectDialogText}
        confirmLabel={t.machines.colab.disconnectButton}
        pendingLabel={t.machines.colab.disconnectingButton}
        isPending={colabOAuth.isDisconnecting}
        onConfirm={() => void handleConfirmColabDisconnect()}
        onCancel={() => setConfirmColabDisconnect(false)}
      />
    </section>
  );
}
