import { AlertCircle, CheckCircle2, Lock, RefreshCw } from 'lucide-react';
import { ColabGpuPicker } from '@/features/machines/components/ColabGpuPicker';
import type { ColabOAuthConnectionStatus } from '@/features/machines/hooks/useColabOAuth';
import type { ColabSpecsStatus } from '@/features/machines/hooks/useColabSpecs';
import type { ColabGpuAccelerator, ColabGpuChoice } from '@/features/machines/schemas';
import { useT } from '@/lib/i18n';

export interface ColabProviderPanelProps {
  oauthStatus: ColabOAuthConnectionStatus;
  oauthErrorMessage: string | null;
  isStarting: boolean;
  isDisconnecting: boolean;
  specsStatus: ColabSpecsStatus;
  eligibleGpus: readonly ColabGpuAccelerator[];
  specsErrorMessage: string | null;
  selectedChoice: ColabGpuChoice;
  onSelectChoice: (choice: ColabGpuChoice) => void;
  onRefreshOAuth: () => Promise<boolean>;
  onRetrySpecs: () => Promise<void>;
  onConnect: () => Promise<void>;
  onRequestDisconnect: () => void;
}

export function ColabProviderPanel({
  oauthStatus,
  oauthErrorMessage,
  isStarting,
  isDisconnecting,
  specsStatus,
  eligibleGpus,
  specsErrorMessage,
  selectedChoice,
  onSelectChoice,
  onRefreshOAuth,
  onRetrySpecs,
  onConnect,
  onRequestDisconnect,
}: ColabProviderPanelProps) {
  const t = useT();
  const showConnectButton = oauthStatus === 'not_connected' || oauthStatus === 'not_configured';

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="min-w-0">
          <h3 translate="no" className="text-base font-semibold text-ink">
            {t.machines.colab.title}
          </h3>
          <p className="mt-1 text-[13px] text-muted">{t.machines.colab.subtitle}</p>
        </div>

        <div className="flex shrink-0 items-center gap-2.5">
          {oauthStatus === 'loading' ? (
            <span className="text-xs text-muted">{t.machines.colab.loadingStatus}</span>
          ) : null}

          {showConnectButton ? (
            <button
              type="button"
              disabled={oauthStatus === 'not_configured' || isStarting}
              onClick={() => void onConnect()}
              className="inline-flex h-9 items-center justify-center rounded-control bg-accent px-4 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50"
            >
              {isStarting ? t.machines.colab.connectingButton : t.machines.colab.connectButton}
            </button>
          ) : null}

          {oauthStatus === 'connected' ? (
            <button
              type="button"
              disabled={isDisconnecting}
              onClick={onRequestDisconnect}
              className="inline-flex h-9 items-center justify-center rounded-control border border-borderRaised bg-raised px-4 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50"
            >
              {isDisconnecting
                ? t.machines.colab.disconnectingButton
                : t.machines.colab.disconnectButton}
            </button>
          ) : null}
        </div>
      </div>

      {oauthStatus === 'not_configured' ? (
        <p className="text-sm text-muted">{t.machines.colab.notConfiguredMessage}</p>
      ) : null}

      {oauthErrorMessage ? (
        <div
          role="alert"
          aria-live="polite"
          className="flex flex-wrap items-center justify-between gap-3 rounded-field border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-2.5 text-sm text-bannerErrorTitle"
        >
          <div className="flex items-center gap-2.5">
            <AlertCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <span>{oauthErrorMessage}</span>
          </div>
          {oauthStatus === 'error' ? (
            <button
              type="button"
              onClick={() => void onRefreshOAuth()}
              className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t.common.retry}</span>
            </button>
          ) : null}
        </div>
      ) : null}

      {oauthStatus === 'connected' ? (
        <div className="space-y-3">
          <div aria-live="polite">
            {specsStatus === 'ready' ? (
              <p className="flex items-center gap-2 text-sm font-medium text-ok">
                <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>
                  {selectedChoice === 'CPU'
                    ? t.machines.colab.panelWorkingCpu
                    : t.machines.colab.panelWorkingGpu.replace('{gpu}', selectedChoice)}
                </span>
              </p>
            ) : specsStatus === 'loading' ? (
              <p className="text-xs text-muted">{t.machines.colab.panelChecking}</p>
            ) : null}
          </div>

          <ColabGpuPicker
            status={specsStatus}
            eligibleGpus={eligibleGpus}
            selectedChoice={selectedChoice}
            onSelectChoice={onSelectChoice}
            onRetry={onRetrySpecs}
            errorMessage={specsErrorMessage}
            radioGroupName="providers-colab-gpu"
          />
        </div>
      ) : null}

      <p className="flex items-center gap-1.5 border-t border-white/10 pt-3.5 text-xs text-muted">
        <Lock className="h-3.5 w-3.5 shrink-0 text-faint" aria-hidden="true" />
        <span>{t.machines.colab.scopeHelp}</span>
      </p>
    </div>
  );
}
