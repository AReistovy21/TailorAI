import { AlertCircle, CheckCircle2, Lock, RefreshCw, X } from 'lucide-react';
import { useState } from 'react';
import { ConfirmActionDialog } from '@/features/providers/components/ConfirmActionDialog';
import { useT } from '@/lib/i18n';
import { useColabGpu } from '../hooks/useColabGpu';
import type { ColabOAuthConnectionStatus, ColabToastKind } from '../hooks/useColabOAuth';
import { useColabSpecs } from '../hooks/useColabSpecs';
import { ColabGpuPicker } from './ColabGpuPicker';

export interface ColabConnectCardProps {
  status: ColabOAuthConnectionStatus;
  errorMessage: string | null;
  isStarting: boolean;
  isDisconnecting: boolean;
  toast: ColabToastKind | null;
  onDismissToast: () => void;
  onNotConnected?: () => void;
  onRefresh: () => Promise<boolean>;
  onConnect: () => Promise<void>;
  onDisconnect: () => Promise<boolean>;
}

export function ColabConnectCard({
  status,
  errorMessage,
  isStarting,
  isDisconnecting,
  toast,
  onDismissToast,
  onNotConnected,
  onRefresh,
  onConnect,
  onDisconnect,
}: ColabConnectCardProps) {
  const t = useT();
  const [confirmDisconnectOpen, setConfirmDisconnectOpen] = useState(false);
  const specs = useColabSpecs({
    enabled: status === 'connected',
    onNotConnected,
  });
  const colabGpu = useColabGpu(specs.eligibleGpus, specs.status === 'ready');

  const handleConfirmDisconnect = async () => {
    await onDisconnect();
    setConfirmDisconnectOpen(false);
  };

  let statusLabel: string | null = null;
  let statusDotClass = 'bg-faint';
  if (status === 'connected') {
    statusLabel = t.machines.colab.statusConnected;
    statusDotClass = 'bg-ok';
  } else if (status === 'not_connected') {
    statusLabel = t.machines.colab.statusNotConnected;
    statusDotClass = 'bg-faint';
  } else if (status === 'not_configured') {
    statusLabel = t.machines.colab.statusNotConfigured;
    statusDotClass = 'bg-warn';
  }

  const showConnectButton = status === 'not_connected' || status === 'not_configured';

  return (
    <section
      aria-labelledby="colab-oauth-heading"
      className="relative overflow-hidden rounded-panel p-5 sm:p-6"
    >
      <div className="provider-glass-blobs" aria-hidden="true">
        <div className="provider-glass-blob -left-10 top-6 h-56 w-56 bg-glowSky opacity-25" />
        <div className="provider-glass-blob left-[35%] top-12 h-64 w-64 bg-glowIndigo opacity-30" />
        <div className="provider-glass-blob -right-10 top-4 h-56 w-56 bg-glowEmerald opacity-25" />
      </div>

      <div className="relative z-10 space-y-4">
        {toast ? (
          <div
            role="status"
            aria-live="polite"
            className={`flex items-center justify-between gap-3 rounded-field border px-4 py-3 text-sm ${
              toast === 'connected'
                ? 'border-ok/30 bg-ok/10 text-ok'
                : 'border-bannerErrorBorder bg-bannerErrorBg text-bannerErrorTitle'
            }`}
          >
            <div className="flex items-center gap-2.5">
              {toast === 'connected' ? (
                <CheckCircle2 className="h-4 w-4 shrink-0 text-ok" aria-hidden="true" />
              ) : (
                <AlertCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
              )}
              <span>
                {toast === 'connected'
                  ? t.machines.colab.toastConnected
                  : t.machines.colab.toastError}
              </span>
            </div>
            <button
              type="button"
              onClick={onDismissToast}
              aria-label={t.machines.colab.dismissToastAria}
              className="rounded-control p-1 text-current/80 transition-colors hover:bg-white/10 hover:text-current focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        ) : null}

        <div className="provider-glass-panel p-5 sm:p-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex min-w-0 items-center gap-3.5">
              <span
                aria-hidden="true"
                className="flex h-10 w-10 shrink-0 items-center justify-center rounded-control bg-[#F9AB00] text-sm font-bold text-slate-950"
              >
                C
              </span>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2.5">
                  <h2
                    id="colab-oauth-heading"
                    className="text-balance text-base font-semibold tracking-tight text-ink"
                  >
                    <span translate="no">{t.machines.colab.title}</span>
                  </h2>
                  {statusLabel ? (
                    <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.04] px-2.5 py-0.5 text-xs font-medium text-muted">
                      <span
                        aria-hidden="true"
                        className={`h-2 w-2 shrink-0 rounded-full ${statusDotClass}`}
                      />
                      <span>{statusLabel}</span>
                    </span>
                  ) : null}
                </div>
                <p className="mt-1 text-sm text-muted">{t.machines.colab.subtitle}</p>
              </div>
            </div>

            <div className="flex shrink-0 items-center gap-2.5">
              {status === 'loading' ? (
                <span className="text-xs text-muted">{t.machines.colab.loadingStatus}</span>
              ) : null}

              {showConnectButton ? (
                <button
                  type="button"
                  disabled={status === 'not_configured' || isStarting}
                  onClick={() => void onConnect()}
                  className="inline-flex h-9 items-center justify-center rounded-control bg-accent px-4 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {isStarting ? t.machines.colab.connectingButton : t.machines.colab.connectButton}
                </button>
              ) : null}

              {status === 'connected' ? (
                <button
                  type="button"
                  disabled={isDisconnecting}
                  onClick={() => setConfirmDisconnectOpen(true)}
                  className="inline-flex h-9 items-center justify-center rounded-control border border-borderRaised bg-raised px-4 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {isDisconnecting
                    ? t.machines.colab.disconnectingButton
                    : t.machines.colab.disconnectButton}
                </button>
              ) : null}
            </div>
          </div>

          {status === 'not_configured' ? (
            <p className="mt-3 text-sm text-muted">{t.machines.colab.notConfiguredMessage}</p>
          ) : null}

          {errorMessage ? (
            <div
              role="alert"
              aria-live="polite"
              className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-field border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-2.5 text-sm text-bannerErrorTitle"
            >
              <div className="flex items-center gap-2.5">
                <AlertCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
                <span>{errorMessage}</span>
              </div>
              {status === 'error' ? (
                <button
                  type="button"
                  onClick={() => void onRefresh()}
                  className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{t.common.retry}</span>
                </button>
              ) : null}
            </div>
          ) : null}

          {status === 'connected' ? (
            <div className="mt-4">
              <ColabGpuPicker
                status={specs.status}
                eligibleGpus={specs.eligibleGpus}
                selectedChoice={colabGpu.selectedChoice}
                onSelectChoice={colabGpu.selectChoice}
                onRetry={specs.refresh}
                errorMessage={specs.errorMessage}
                radioGroupName="machines-colab-gpu"
              />
            </div>
          ) : null}

          <p className="mt-4 flex items-center gap-1.5 border-t border-white/10 pt-3.5 text-xs text-muted">
            <Lock className="h-3.5 w-3.5 shrink-0 text-faint" aria-hidden="true" />
            <span>{t.machines.colab.scopeHelp}</span>
          </p>
        </div>
      </div>

      <ConfirmActionDialog
        open={confirmDisconnectOpen}
        title={t.machines.colab.disconnectDialogTitle}
        description={t.machines.colab.disconnectDialogText}
        confirmLabel={t.machines.colab.disconnectButton}
        pendingLabel={t.machines.colab.disconnectingButton}
        isPending={isDisconnecting}
        onConfirm={() => void handleConfirmDisconnect()}
        onCancel={() => setConfirmDisconnectOpen(false)}
      />
    </section>
  );
}
