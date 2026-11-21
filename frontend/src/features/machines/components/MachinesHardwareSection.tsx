import { AlertCircle, Cpu, HardDrive, Monitor, RefreshCw } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Progress } from '@/components/ui/progress';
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
  const usedMb = Math.max(0, gpu.vramTotalMb - gpu.vramFreeMb);
  const usedPercent = gpu.vramTotalMb > 0 ? Math.round((usedMb / gpu.vramTotalMb) * 100) : 0;
  const bwMeta = describeBandwidthSource(gpu.bandwidthSource);

  return (
    <div className="rounded-xl border border-borderSubtle bg-elevated p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p translate="no" className="truncate text-sm font-semibold text-[#F8FAFC]">
            {gpu.name}
          </p>
          <p className="mt-0.5 text-xs text-[#94A3B8]">
            VRAM libera:{' '}
            <span className="font-mono tabular-nums text-[#F8FAFC]">
              {formatMb(gpu.vramFreeMb)}
            </span>{' '}
            su{' '}
            <span className="font-mono tabular-nums text-[#F8FAFC]">
              {formatMb(gpu.vramTotalMb)}
            </span>
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-xs font-medium tabular-nums text-[#F8FAFC]">
            {formatBandwidth(gpu.memoryBandwidthGbs)}
          </span>
          <Badge variant={bwMeta.variant}>{bwMeta.label}</Badge>
        </div>
      </div>
      <div className="mt-3">
        <Progress
          value={usedPercent}
          label={`Utilizzo VRAM ${gpu.name}`}
          indicatorClassName={usedPercent >= 90 ? 'bg-statusWarning' : 'bg-primary'}
        />
      </div>
    </div>
  );
}

function MachineCard({ machine }: { machine: Machine }) {
  const { hardware } = machine;

  return (
    <article className="rounded-2xl border border-borderSubtle bg-surface p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex flex-wrap items-center gap-2">
          <h3 translate="no" className="truncate text-base font-semibold text-[#F8FAFC]">
            {machine.name}
          </h3>
          <Badge variant="success">Online</Badge>
          <Badge variant={machine.isLocal ? 'info' : 'neutral'}>
            {machine.isLocal ? 'Questa macchina' : 'Remota'}
          </Badge>
        </div>
      </div>

      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        <div className="rounded-xl border border-borderSubtle bg-elevated p-4">
          <div className="flex items-center gap-2 text-xs text-[#94A3B8]">
            <Monitor className="h-3.5 w-3.5 shrink-0 text-primaryBright" aria-hidden="true" />
            <span>Sistema operativo</span>
          </div>
          <p translate="no" className="mt-2 truncate text-sm font-semibold text-[#F8FAFC]">
            {hardware.os} {hardware.osVersion}
          </p>
          <p className="mt-0.5 font-mono text-xs tabular-nums text-[#94A3B8]">
            {hardware.cpuCount} core CPU
          </p>
        </div>

        <div className="rounded-xl border border-borderSubtle bg-elevated p-4">
          <div className="flex items-center gap-2 text-xs text-[#94A3B8]">
            <Cpu className="h-3.5 w-3.5 shrink-0 text-primaryBright" aria-hidden="true" />
            <span>RAM totale</span>
          </div>
          <p className="mt-2 font-mono text-lg font-semibold tabular-nums text-[#F8FAFC]">
            {formatBytes(hardware.ramTotalBytes)}
          </p>
        </div>

        <div className="rounded-xl border border-borderSubtle bg-elevated p-4">
          <div className="flex items-center gap-2 text-xs text-[#94A3B8]">
            <HardDrive className="h-3.5 w-3.5 shrink-0 text-primaryBright" aria-hidden="true" />
            <span>Disco libero</span>
          </div>
          <p className="mt-2 font-mono text-lg font-semibold tabular-nums text-[#F8FAFC]">
            {formatBytes(hardware.diskFreeBytes)}
          </p>
        </div>
      </div>

      <div className="mt-4 space-y-2.5">
        <p className="text-xs font-medium text-[#94A3B8]">Acceleratori GPU e banda di memoria</p>
        {hardware.gpus.length === 0 ? (
          <div className="rounded-xl border border-borderSubtle bg-elevated px-4 py-3 text-xs text-[#94A3B8]">
            Nessuna GPU rilevata (modalità solo CPU).
          </div>
        ) : (
          <div className="grid gap-3">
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
  return (
    <section aria-labelledby="machines-hardware-heading" className="space-y-4">
      <div>
        <h2
          id="machines-hardware-heading"
          className="text-balance text-lg font-semibold tracking-tight text-[#F8FAFC]"
        >
          Inventario hardware
        </h2>
        <p className="mt-0.5 text-sm text-[#94A3B8]">
          Risorse locali rilevate: GPU, VRAM, RAM, spazio su disco e banda di memoria.
        </p>
      </div>

      {status === 'loading' ? (
        <div className="rounded-2xl border border-borderSubtle bg-surface p-6 text-sm text-[#94A3B8]">
          Caricamento macchine e inventario hardware…
        </div>
      ) : null}

      {status === 'error' ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-statusDanger/40 bg-statusDanger/10 p-6 text-sm text-statusDanger"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{errorMessage ?? 'Errore durante il caricamento delle macchine.'}</span>
          </div>
          <button
            type="button"
            onClick={() => void onRetry()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-borderSubtle bg-elevated px-3 py-1.5 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Riprova</span>
          </button>
        </div>
      ) : null}

      {status === 'ready' && machines.length === 0 ? (
        <div className="rounded-2xl border border-borderSubtle bg-surface p-6 text-sm text-[#94A3B8]">
          Nessuna macchina disponibile.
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
