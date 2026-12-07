import { AlertCircle, Loader2, RefreshCw } from 'lucide-react';
import { Link } from 'react-router-dom';
import { GLASS_INSET_CLASS } from '@/components/ui/GlassPanel';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import type { ColabSpecsStatus } from '../hooks/useColabSpecs';
import type { ColabGpuAccelerator, ColabGpuChoice } from '../schemas';

export interface ColabGpuPickerProps {
  status: ColabSpecsStatus;
  eligibleGpus: readonly ColabGpuAccelerator[];
  selectedChoice: ColabGpuChoice;
  onSelectChoice: (choice: ColabGpuChoice) => void;
  onRetry: () => Promise<void>;
  errorMessage?: string | null;
  showConnectLink?: boolean;
  radioGroupName?: string;
}

export function ColabGpuPicker({
  status,
  eligibleGpus,
  selectedChoice,
  onSelectChoice,
  onRetry,
  errorMessage = null,
  showConnectLink = false,
  radioGroupName = 'colab-gpu-choice',
}: ColabGpuPickerProps) {
  const t = useT();

  if (status === 'idle') {
    return null;
  }

  const isDisabled = status !== 'ready';
  const chipValues: ColabGpuChoice[] =
    status === 'ready' ? [...eligibleGpus, 'CPU'] : ['CPU'];

  return (
    <div className={cn(GLASS_INSET_CLASS, 'space-y-3 p-4')}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-semibold text-ink">{t.machines.colab.gpuHeading}</p>
        <div aria-live="polite" className="min-h-[1rem]">
          {status === 'loading' ? (
            <span className="inline-flex items-center gap-1.5 text-xs text-muted">
              <Loader2
                className="h-3.5 w-3.5 animate-spin motion-reduce:animate-none"
                aria-hidden="true"
              />
              <span>{t.machines.colab.checkingSpecs}</span>
            </span>
          ) : null}
        </div>
      </div>

      {status === 'not_connected' && showConnectLink ? (
        <div
          role="alert"
          aria-live="polite"
          className="flex flex-wrap items-center justify-between gap-2 rounded-field border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-2.5 text-xs text-bannerErrorTitle"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <span>{t.errors.codes.colab_not_connected}</span>
          </div>
          <Link
            to="/machines"
            className="font-semibold text-accent underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {t.machines.colab.connectColabLink}
          </Link>
        </div>
      ) : null}

      {status === 'unreachable' || status === 'error' ? (
        <div
          role="alert"
          aria-live="polite"
          className="flex flex-wrap items-center justify-between gap-2 rounded-field border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-2.5 text-xs text-bannerErrorTitle"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <span>
              {status === 'unreachable'
                ? t.machines.colab.unreachableMessage
                : (errorMessage ?? t.machines.colab.specsLoadError)}
            </span>
          </div>
          <button
            type="button"
            onClick={() => void onRetry()}
            className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <RefreshCw className="h-3 w-3" aria-hidden="true" />
            <span>{t.common.retry}</span>
          </button>
        </div>
      ) : null}

      {status === 'ready' || status === 'unreachable' || status === 'error' ? (
        <fieldset disabled={isDisabled} className="space-y-2.5">
          <legend className="sr-only">{t.machines.colab.gpuHeading}</legend>
          <div className="flex flex-wrap gap-2">
            {chipValues.map((value) => {
              const isSelected = !isDisabled && selectedChoice === value;
              const isCpu = value === 'CPU';

              return (
                <label
                  key={value}
                  className={cn(
                    'inline-flex items-center rounded-full border px-3.5 py-1.5 text-xs font-medium transition-colors focus-within:ring-2 focus-within:ring-accent',
                    isDisabled
                      ? 'cursor-not-allowed border-white/10 bg-white/[0.02] text-faint opacity-55'
                      : isSelected
                        ? 'cursor-pointer border-accent bg-accent/15 text-ink shadow-[0_0_16px_rgb(56_189_248_/_0.22)]'
                        : 'cursor-pointer border-white/15 bg-white/[0.04] text-muted hover:border-white/30 hover:text-ink',
                  )}
                >
                  <input
                    type="radio"
                    name={radioGroupName}
                    value={value}
                    checked={isSelected}
                    disabled={isDisabled}
                    onChange={() => onSelectChoice(value)}
                    className="sr-only"
                  />
                  <span translate={isCpu ? undefined : 'no'}>
                    {isCpu ? t.machines.colab.cpuOption : value}
                  </span>
                </label>
              );
            })}
          </div>
        </fieldset>
      ) : null}

      {status === 'ready' ? (
        <p className="text-[11.5px] text-muted">{t.machines.colab.gpuDisclaimer}</p>
      ) : null}
    </div>
  );
}
