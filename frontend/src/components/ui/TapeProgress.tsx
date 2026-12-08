import { cn } from '@/lib/utils';

export type TapeProgressTone = 'default' | 'success' | 'danger' | 'warning';

export interface TapeProgressProps {
  value: number;
  label: string;
  tone?: TapeProgressTone;
  className?: string;
}

const TICKS = Array.from({ length: 101 }, (_, index) => index);

const FILL_TONE_CLASS: Record<TapeProgressTone, string> = {
  default: 'bg-[#F5C547]',
  success: 'bg-[#EAB308]',
  warning: 'bg-[#F59E0B]',
  danger: 'bg-[#F59E0B]/80',
};

export function TapeProgress({
  value,
  label,
  tone = 'default',
  className,
}: TapeProgressProps) {
  const clamped = Math.min(100, Math.max(0, Math.round(value)));

  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={clamped}
      className={cn(
        'relative flex h-8 w-full min-w-0 select-none items-stretch overflow-hidden rounded-lg border border-[#8A6D2F]/60 bg-[#F3E8C8] shadow-inner',
        className,
      )}
    >
      {/* Metal ferrule tip on the 0-end of the measuring tape */}
      <div
        aria-hidden="true"
        className="relative z-20 flex w-2.5 shrink-0 items-center justify-center border-r border-[#57534E]/70 bg-gradient-to-b from-[#E7E5E4] via-[#A8A29E] to-[#78716C]"
      >
        <span className="h-1 w-1 rounded-full bg-[#44403C]/80" />
      </div>

      {/* Measuring band track (0% to 100%) */}
      <div className="relative min-w-0 flex-1 overflow-hidden">
        {/* Saturated filled segment */}
        <div
          data-tape-fill=""
          className={cn(
            'absolute inset-0 origin-left transition-transform duration-300 ease-out motion-reduce:transition-none',
            FILL_TONE_CLASS[tone],
          )}
          style={{ transform: `scaleX(${clamped / 100})` }}
        />

        {/* Subtle woven tape sheen */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 top-0 h-px bg-white/40"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 bottom-0 h-px bg-[#6B4F1D]/25"
        />

        {/* Centimetre-style ticks and decade numbers (decorative) */}
        <div
          data-tape-scale=""
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 z-10"
        >
          {TICKS.map((tick) => {
            const isMajor = tick % 10 === 0;
            const isMedium = !isMajor && tick % 5 === 0;
            const isOddDecade = isMajor && (tick / 10) % 2 === 1;

            return (
              <div
                key={tick}
                className={cn(
                  'absolute top-0',
                  !isMajor && !isMedium && 'hidden sm:block',
                )}
                style={{ left: `${tick}%` }}
              >
                <span
                  className={cn(
                    'block -translate-x-1/2 bg-[#2D220E]',
                    isMajor
                      ? 'h-3 w-[1.5px] opacity-85'
                      : isMedium
                        ? 'h-2 w-px opacity-60'
                        : 'h-1.5 w-px opacity-35',
                  )}
                />
                {isMajor ? (
                  <span
                    data-tape-number=""
                    aria-hidden="true"
                    className={cn(
                      'mt-0.5 block font-mono text-[9px] font-semibold leading-none tabular-nums text-[#2D220E]/85',
                      isOddDecade && 'hidden sm:block',
                      tick === 0
                        ? 'translate-x-0.5'
                        : tick === 100
                          ? '-translate-x-full pr-0.5'
                          : '-translate-x-1/2',
                    )}
                  >
                    {tick}
                  </span>
                ) : null}
              </div>
            );
          })}
        </div>

        {/* Thin dark index line + brass cursor at current progress */}
        <div
          data-tape-cursor=""
          aria-hidden="true"
          className="pointer-events-none absolute inset-y-0 z-20 -translate-x-1/2 transition-[left] duration-300 ease-out motion-reduce:transition-none"
          style={{ left: `${clamped}%` }}
        >
          <div className="mx-auto h-2 w-2.5 rounded-b-[2px] border border-[#6B4710] bg-gradient-to-b from-[#FDE68A] via-[#D97706] to-[#92400E] shadow-sm" />
          <div className="mx-auto h-full w-[1.5px] bg-[#1C1407]/85" />
        </div>
      </div>

      {/* Subtle metal end-cap on the 100-end */}
      <div
        aria-hidden="true"
        className="relative z-20 w-1.5 shrink-0 border-l border-[#57534E]/50 bg-gradient-to-b from-[#D6D3D1] via-[#A8A29E] to-[#78716C]"
      />
    </div>
  );
}
