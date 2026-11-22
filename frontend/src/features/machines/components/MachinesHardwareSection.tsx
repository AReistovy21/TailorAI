import { AlertCircle, Cpu, HardDrive, Monitor, RefreshCw } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Progress } from '@/components/ui/progress';
import { useLanguage } from '@/lib/i18n';
import { describeBandwidthSource, formatBandwidth, formatBytes, formatMb } from '../format';
import type { MachinesStatus } from '../hooks/useMachines';
import type { Gpu, Machine } from '../schemas';

export interface MachinesHardwareSectionProps {
  machines: Machine[];
  status: MachinesStatus;
  errorMessage: string | null;
  onRetry: () => Promise<void>;
}

function GpuCard({ gpu }: { gpu: Gpu }) {
  const { language, t } = useLanguage();
  const usedMb = Math.max(0, gpu.vramTotalMb - gpu.vramFreeMb);
  const usedPercent = gpu.vramTotalMb > 0 ? Math.round((usedMb / gpu.vramTotalMb) * 100) : 0;
  const bwMeta = describeBandwidthSource(gpu.bandwidthSource, t);

  return (
    <div className="rounded-field border border-border bg-page p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p translate="no" className="truncate text-sm font-semibold text-ink">
            {gpu.name}
          </p>
          <p className="mt-0.5 text-xs text-muted">
            {t.machines.vramFreePrefix}{' '}
            <span className="font-mono tabular-nums text-ink">
              {formatMb(gpu.vramFreeMb, language)}
            </span>{' '}
            {t.machines.vramFreeOf}{' '}
            <span className="font-mono tabular-nums text-ink">
              {formatMb(gpu.vramTotalMb, language)}
            </span>
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-xs font-medium tabular-nums text-ink">
            {formatBandwidth(gpu.memoryBandwidthGbs, language, t)}
          </span>
          <Badge variant={bwMeta.variant}>{bwMeta.label}</Badge>
        </div>
      </div>
      <div className="mt-3">
        <Progress
          value={usedPercent}
          label={`${t.machines.vramUsageAriaPrefix} ${gpu.name}`}
          indicatorClassName={usedPercent >= 90 ? 'bg-warn' : 'bg-accent'}
        />
      </div>
    </div>
  );
}

function MachineCard({ machine }: { machine: Machine }) {
  const { language, t } = useLanguage();
  const { hardware } = machine;
  const primaryGpu = hardware.gpus[0];
  const primaryVramUsedPct =
    primaryGpu && primaryGpu.vramTotalMb > 0
      ? Math.round(
          (Math.max(0, primaryGpu.vramTotalMb - primaryGpu.vramFreeMb) / primaryGpu.vramTotalMb) *
            100,
        )
      : 0;

  return (
    <article className="space-y-4">
      <div className="grid gap-4 lg:grid-cols-12">
        <div className="rounded-panel border border-border bg-surface p-5 lg:col-span-8">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <h3 translate="no" className="text-[15px] font-semibold text-ink">
                {machine.name}
              </h3>
              <Badge variant="success">{t.machines.onlineBadge}</Badge>
              <Badge variant={machine.isLocal ? 'info' : 'neutral'}>
                {machine.isLocal ? t.machines.localMachineBadge : t.machines.remoteMachineBadge}
              </Badge>
            </div>
            <span className="text-xs text-muted">{t.machines.telemetryLabel}</span>
          </div>

          <div className="mt-4 grid gap-3 sm:grid-cols-3">
            <div className="rounded-field border border-border bg-page p-4">
              <div className="flex items-center gap-2 text-xs text-muted">
                <Monitor className="h-3.5 w-3.5 shrink-0 text-accent" aria-hidden="true" />
                <span>{t.machines.osLabel}</span>
              </div>
              <p translate="no" className="mt-2 truncate text-sm font-semibold text-ink">
                {hardware.os} {hardware.osVersion}
              </p>
              <p className="mt-0.5 font-mono text-xs tabular-nums text-muted">
                {hardware.cpuCount} {t.machines.cpuCoresSuffix}
              </p>
            </div>

            <div className="rounded-field border border-border bg-page p-4">
              <div className="flex items-center gap-2 text-xs text-muted">
                <Cpu className="h-3.5 w-3.5 shrink-0 text-ok" aria-hidden="true" />
                <span>{t.machines.totalRamLabel}</span>
              </div>
              <p className="mt-2 font-mono text-lg font-semibold tabular-nums text-ink">
                {formatBytes(hardware.ramTotalBytes, language, t)}
              </p>
            </div>

            <div className="rounded-field border border-border bg-page p-4">
              <div className="flex items-center gap-2 text-xs text-muted">
                <HardDrive className="h-3.5 w-3.5 shrink-0 text-glowRose" aria-hidden="true" />
                <span>{t.machines.freeDiskLabel}</span>
              </div>
              <p className="mt-2 font-mono text-lg font-semibold tabular-nums text-ink">
                {formatBytes(hardware.diskFreeBytes, language, t)}
              </p>
            </div>
          </div>
        </div>

        <div className="flex flex-col justify-between rounded-panel border border-border bg-surface p-5 lg:col-span-4">
          <h3 className="text-[15px] font-semibold text-ink">
            {t.machines.resourceUtilizationHeading}
          </h3>
          <dl className="mt-4 space-y-3 text-xs">
            <div className="flex items-center justify-between gap-2">
              <dt className="flex items-center gap-2 text-muted">
                <span className="h-2 w-2 rounded-full bg-glowRose" aria-hidden="true" />
                <span>{t.machines.gpuAcceleratorsLabel}</span>
              </dt>
              <dd className="font-mono font-semibold tabular-nums text-ink">
                {hardware.gpus.length}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-2">
              <dt className="flex items-center gap-2 text-muted">
                <span className="h-2 w-2 rounded-full bg-ok" aria-hidden="true" />
                <span>{t.machines.nodeStatusLabel}</span>
              </dt>
              <dd className="font-mono font-semibold tabular-nums text-ok">
                {machine.status === 'online' ? t.machines.nodeStatusOnline : machine.status}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-2">
              <dt className="flex items-center gap-2 text-muted">
                <span className="h-2 w-2 rounded-full bg-accent" aria-hidden="true" />
                <span>{t.machines.vramInUseLabel}</span>
              </dt>
              <dd className="font-mono font-semibold tabular-nums text-ink">
                {primaryGpu ? `${primaryVramUsedPct}%` : t.common.notAvailableShort}
              </dd>
            </div>
          </dl>
          <p className="mt-4 text-[11px] text-faint">{t.machines.telemetryFootnote}</p>
        </div>
      </div>

      <div className="rounded-panel border border-border bg-surface p-5">
        <p className="text-xs font-medium text-muted">{t.machines.gpusAndBandwidthHeading}</p>
        {hardware.gpus.length === 0 ? (
          <div className="mt-3 rounded-field border border-border bg-page px-4 py-3 text-xs text-muted">
            {t.machines.cpuOnlyEmpty}
          </div>
        ) : (
          <div className="mt-3 grid gap-3">
            {hardware.gpus.map((gpu, index) => (
              <GpuCard key={`${gpu.name}-${index}`} gpu={gpu} />
            ))}
          </div>
        )}
      </div>
    </article>
  );
}

export function MachinesHardwareSection({
  machines,
  status,
  errorMessage,
  onRetry,
}: MachinesHardwareSectionProps) {
  const t = useLanguage().t;

  return (
    <section aria-labelledby="machines-hardware-heading" className="space-y-4">
      <div>
        <h2
          id="machines-hardware-heading"
          className="text-balance text-lg font-semibold tracking-tight text-ink"
        >
          {t.machines.hardwareHeading}
        </h2>
        <p className="mt-0.5 text-sm text-muted">{t.machines.hardwareSubtitle}</p>
      </div>

      {status === 'loading' ? (
        <div className="rounded-panel border border-border bg-surface p-6 text-sm text-muted">
          {t.machines.hardwareLoading}
        </div>
      ) : null}

      {status === 'error' ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-panel border border-bannerErrorBorder bg-bannerErrorBg p-6 text-sm text-bannerErrorTitle"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <span>{errorMessage ?? t.machines.hardwareLoadError}</span>
          </div>
          <button
            type="button"
            onClick={() => void onRetry()}
            className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.common.retry}</span>
          </button>
        </div>
      ) : null}

      {status === 'ready' && machines.length === 0 ? (
        <div className="rounded-panel border border-border bg-surface p-6 text-sm text-muted">
          {t.machines.hardwareEmpty}
        </div>
      ) : null}

      {status === 'ready' && machines.length > 0 ? (
        <div className="space-y-4">
          {machines.map((machine) => (
            <MachineCard key={machine.id} machine={machine} />
          ))}
        </div>
      ) : null}
    </section>
  );
}
