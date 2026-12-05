import { AlertCircle, AlertTriangle, RefreshCw, ShieldCheck } from 'lucide-react';
import { GLASS_INSET_CLASS, GlassPanel } from '@/components/ui/GlassPanel';
import { StatusPill } from '@/components/ui/StatusPill';
import { useLanguage, useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import type { SandboxLoadStatus, VerificationDomainError } from '../hooks/useSandboxStatus';
import { getVerificationCopy } from '../i18n';
import type { SandboxStatus } from '../schemas';

export interface SandboxStatusBannerProps {
  status: SandboxLoadStatus;
  sandbox: SandboxStatus | null;
  error: VerificationDomainError | null;
  onRetry: () => Promise<void>;
}

export function SandboxStatusBanner({
  status,
  sandbox,
  error,
  onRetry,
}: SandboxStatusBannerProps) {
  const { language } = useLanguage();
  const t = useT();
  const copy = getVerificationCopy(language);

  if (status === 'loading') {
    return (
      <GlassPanel
        aria-live="polite"
        className="flex items-center justify-between gap-3 py-4 text-xs text-muted"
      >
        <span>{copy.sandbox.loading}</span>
        <StatusPill tone="info" label={t.jobs.connectingBadge} />
      </GlassPanel>
    );
  }

  if (status === 'error') {
    return (
      <div
        role="alert"
        className="flex flex-wrap items-center justify-between gap-3 rounded-[28px] border border-bannerErrorBorder bg-bannerErrorBg p-5 text-xs text-bannerErrorTitle"
      >
        <div className="flex items-start gap-2.5">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
          <div className="min-w-0 space-y-1">
            <p className="text-sm font-semibold text-ink">{error?.message ?? copy.sandbox.errorTitle}</p>
            {error?.code ? (
              <code translate="no" className="block font-mono text-[11px] text-bannerErrorTitle">
                {error.code}
              </code>
            ) : null}
            {error?.serverMessage && error.serverMessage !== error.message ? (
              <p className="break-words text-bannerErrorTitle">{error.serverMessage}</p>
            ) : null}
            <p className="text-ink/80">{copy.sandbox.disabledGatesNote}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => void onRetry()}
          className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{t.common.retry}</span>
        </button>
      </div>
    );
  }

  if (!sandbox || !sandbox.available) {
    return (
      <div
        role="alert"
        className="flex flex-wrap items-center justify-between gap-3 rounded-[28px] border border-bannerErrorBorder bg-bannerErrorBg p-5 text-xs text-bannerErrorTitle"
      >
        <div className="flex items-start gap-2.5">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
          <div className="min-w-0 space-y-1">
            <p className="text-sm font-semibold text-ink">{copy.sandbox.unavailableTitle}</p>
            <p className="break-words text-bannerErrorTitle">
              {sandbox?.reason ?? copy.sandbox.unavailableFallback}
            </p>
            <p className="text-ink/80">{copy.sandbox.disabledGatesNote}</p>
          </div>
        </div>
        <StatusPill tone="danger" label={copy.sandbox.unknownRuntime} />
      </div>
    );
  }

  if (!sandbox.rootless) {
    return (
      <div
        role="alert"
        className="flex flex-wrap items-center justify-between gap-3 rounded-[28px] border border-bannerWarnBorder bg-bannerWarnBg p-5 text-xs text-bannerWarnTitle"
      >
        <div className="flex items-start gap-2.5">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-warn" aria-hidden="true" />
          <div className="min-w-0 space-y-1">
            <p className="text-sm font-semibold text-ink">{copy.sandbox.notRootlessTitle}</p>
            <p className="text-bannerWarnTitle">{copy.sandbox.notRootlessDescription}</p>
            <p className="text-ink/80">{copy.sandbox.disabledGatesNote}</p>
          </div>
        </div>
        <StatusPill
          tone="warning"
          label={`${sandbox.runtime ?? copy.sandbox.unknownRuntime} · rootless: ${copy.sandbox.no}`}
        />
      </div>
    );
  }

  return (
    <GlassPanel className="flex flex-wrap items-center justify-between gap-3 py-4">
      <div className="flex items-center gap-2.5 text-xs">
        <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-400" aria-hidden="true" />
        <span className="font-medium text-ink">{copy.sandbox.readyLabel}</span>
      </div>
      <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted">
        <span className={cn(GLASS_INSET_CLASS, 'px-2.5 py-1 font-mono')} translate="no">
          {copy.sandbox.runtimeLabel}: {sandbox.runtime ?? copy.sandbox.unknownRuntime}
        </span>
        <span className={cn(GLASS_INSET_CLASS, 'px-2.5 py-1 font-mono')}>
          {copy.sandbox.rootlessLabel}: {copy.sandbox.yes}
        </span>
        <span className={cn(GLASS_INSET_CLASS, 'px-2.5 py-1 font-mono')}>
          {copy.sandbox.imageLabel}: {sandbox.imagePresent ? copy.sandbox.yes : copy.sandbox.no}
        </span>
      </div>
    </GlassPanel>
  );
}
