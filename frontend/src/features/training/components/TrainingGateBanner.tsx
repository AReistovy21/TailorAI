import { AlertCircle, Cpu, RefreshCw } from 'lucide-react';
import { GLASS_INSET_CLASS, GlassPanel } from '@/components/ui/GlassPanel';
import { StatusPill } from '@/components/ui/StatusPill';
import type { Machine } from '@/features/machines/schemas';
import { cn } from '@/lib/utils';
import { COLAB_MACHINE_ID } from '../constants';
import { formatVramGb } from '../format';
import type { GateLoadStatus, TrainingErrorState } from '../hooks/useTrainingSetup';
import { useTrainingT } from '../i18n';
import type { TrainingGate } from '../schemas';

export interface TrainingGateBannerProps {
  machines: Machine[];
  machinesAvailable: boolean;
  colabConnected?: boolean;
  selectedMachineId: string;
  onMachineChange: (machineId: string) => void;
  gateStatus: GateLoadStatus;
  gateError: TrainingErrorState | null;
  qloraGate: TrainingGate | null;
  lora16Gate: TrainingGate | null;
  onRetry: () => Promise<void>;
}

function GateMethodCard({
  title,
  spec,
  gate,
}: {
  title: string;
  spec: string;
  gate: TrainingGate;
}) {
  const { language, t, tt } = useTrainingT();
  const freeText =
    gate.freeVramGb === null
      ? tt.gate.noGpuReported
      : formatVramGb(gate.freeVramGb, language, t.common.unavailable);
  const reqText = formatVramGb(gate.requiredVramGb, language, t.common.unavailable);

  return (
    <div
      className={cn(
        GLASS_INSET_CLASS,
        'flex flex-col justify-between gap-2.5 p-4',
        gate.allowed ? 'border-emerald-400/25' : 'border-rose-400/30',
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="text-sm font-semibold text-ink">{title}</h3>
          <p className="mt-0.5 text-xs text-muted">{spec}</p>
        </div>
        <StatusPill
          tone={gate.allowed ? 'success' : 'danger'}
          label={gate.allowed ? tt.gate.allowedPill : tt.gate.blockedPill}
        />
      </div>

      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 font-mono text-xs tabular-nums text-muted">
        <span>
          {tt.gate.freeVramLabel}: <strong className="font-semibold text-ink">{freeText}</strong>
        </span>
        <span>
          {tt.gate.requiredVramLabel}: <strong className="font-semibold text-ink">{reqText}</strong>
        </span>
      </div>

      {!gate.allowed && gate.reason ? (
        <p className="break-words text-xs text-rose-300">{gate.reason}</p>
      ) : null}
    </div>
  );
}

export function TrainingGateBanner({
  machines,
  machinesAvailable,
  colabConnected = false,
  selectedMachineId,
  onMachineChange,
  gateStatus,
  gateError,
  qloraGate,
  lora16Gate,
  onRetry,
}: TrainingGateBannerProps) {
  const { t, tt } = useTrainingT();
  const isColabSelected = colabConnected && selectedMachineId === COLAB_MACHINE_ID;
  const hasAnyMachine = machinesAvailable || colabConnected;

  return (
    <GlassPanel aria-labelledby="training-gate-heading" className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-2.5">
          <Cpu className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
          <div>
            <h2
              id="training-gate-heading"
              className="text-[17px] font-semibold tracking-tight text-ink"
            >
              {tt.gate.heading}
            </h2>
            <p className="mt-0.5 text-xs text-muted">{tt.gate.subtitle}</p>
          </div>
        </div>

        <div className="min-w-[200px]">
          <label htmlFor="training-gate-machine" className="block text-[11px] font-medium text-muted">
            {tt.gate.machineLabel}
          </label>
          <select
            id="training-gate-machine"
            disabled={!hasAnyMachine}
            value={selectedMachineId}
            onChange={(event) => onMachineChange(event.target.value)}
            className={cn(
              GLASS_INSET_CLASS,
              'mt-1 w-full px-3 py-1.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-65',
            )}
            style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
          >
            {hasAnyMachine ? (
              <>
                {machines.map((machine) => (
                  <option key={machine.id} value={machine.id}>
                    {machine.isLocal ? tt.gate.localMachineOption : machine.name}
                  </option>
                ))}
                {colabConnected && !machines.some((m) => m.id === COLAB_MACHINE_ID) ? (
                  <option value={COLAB_MACHINE_ID}>{tt.gate.colabMachineOption}</option>
                ) : null}
              </>
            ) : (
              <option value="">{tt.gate.localMachineOption}</option>
            )}
          </select>
        </div>
      </div>

      {isColabSelected ? (
        <div className={cn(GLASS_INSET_CLASS, 'px-4 py-3 text-xs text-muted')}>
          {tt.gate.colabGateSkipped}
        </div>
      ) : null}

      {!isColabSelected && gateStatus === 'loading' ? (
        <div className={cn(GLASS_INSET_CLASS, 'px-4 py-3 text-xs text-muted')}>
          {tt.gate.loading}
        </div>
      ) : null}

      {!isColabSelected && gateStatus === 'error' && gateError ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg p-4 text-xs text-bannerErrorTitle"
        >
          <div className="flex items-start gap-2">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <div className="space-y-0.5">
              <p className="font-medium text-ink">{gateError.message}</p>
              {gateError.code ? (
                <code translate="no" className="font-mono text-[11px] text-bannerErrorTitle">
                  {gateError.code}
                </code>
              ) : null}
              {gateError.serverMessage && gateError.serverMessage !== gateError.message ? (
                <p className="break-words text-bannerErrorTitle">{gateError.serverMessage}</p>
              ) : null}
            </div>
          </div>
          <button
            type="button"
            onClick={() => void onRetry()}
            className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.common.retry}</span>
          </button>
        </div>
      ) : null}

      {!isColabSelected && gateStatus === 'ready' && qloraGate && lora16Gate ? (
        <div className="grid gap-3 md:grid-cols-2">
          <GateMethodCard
            title={tt.gate.qloraTitle}
            spec={tt.gate.qloraSpec}
            gate={qloraGate}
          />
          <GateMethodCard
            title={tt.gate.lora16Title}
            spec={tt.gate.lora16Spec}
            gate={lora16Gate}
          />
        </div>
      ) : null}
    </GlassPanel>
  );
}
