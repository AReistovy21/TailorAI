import { Fragment, useEffect, useRef, useState } from 'react';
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
  const trackRef = useRef<HTMLDivElement | null>(null);
  const [trackWidth, setTrackWidth] = useState<number | null>(null);

  useEffect(() => {
    const el = trackRef.current;
    if (!el || typeof ResizeObserver === 'undefined') {
      return;
    }

    const observer = new ResizeObserver((entries) => {
      const entry = entries[0];
      if (!entry) {
        return;
      }
      setTrackWidth(entry.contentRect.width);
    });
    observer.observe(el);

    return () => {
      observer.disconnect();
    };
  }, []);

  const isVeryNarrow = trackWidth !== null && trackWidth < 360;
  const isNarrow = trackWidth !== null && trackWidth < 480;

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
      <div ref={trackRef} className="relative min-w-0 flex-1 overflow-hidden">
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

        {/* Centimetre-style ticks (bottom) and decade numbers (top, non-overlapping) */}
        <div
          data-tape-scale=""
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 z-10"
        >
          {TICKS.map((tick) => {
            const isMajor = tick % 10 === 0;
            const isMedium = !isMajor && tick % 5 === 0;
            const showTick = isVeryNarrow ? isMajor : isNarrow ? isMajor || isMedium : true;
            if (!showTick) {
              return null;
            }

            const showNumber = isMajor && (!isVeryNarrow || tick === 0 || tick === 50 || tick === 100);

            return (
              <Fragment key={tick}>
                {showNumber ? (
                  <span
                    data-tape-number=""
                    aria-hidden="true"
                    className={cn(
                      'absolute top-1 font-mono text-[9px] font-semibold leading-none tabular-nums text-[#2D220E]/85',
                      tick === 0
                        ? 'translate-x-0.5'
                        : tick === 100
                          ? '-translate-x-full pr-0.5'
                          : '-translate-x-1/2',
                    )}
                    style={{ left: `${tick}%` }}
                  >
                    {tick}
                  </span>
                ) : null}
                <span
                  data-tape-tick=""
                  className={cn(
                    'absolute bottom-0 -translate-x-1/2 bg-[#2D220E]',
                    isMajor
                      ? 'h-3 w-[1.5px] opacity-85'
                      : isMedium
                        ? 'h-2 w-px opacity-60'
                        : 'h-1.5 w-px opacity-35',
                  )}
                  style={{ left: `${tick}%` }}
                />
              </Fragment>
            );
          })}
        </div>

        {/* Thin dark index line + brass cursor at bottom edge (never covers top numbers) */}
        <div
          data-tape-cursor=""
          aria-hidden="true"
          className="pointer-events-none absolute bottom-0 z-20 flex -translate-x-1/2 flex-col items-center transition-[left] duration-300 ease-out motion-reduce:transition-none"
          style={{ left: `${clamped}%` }}
        >
          <div className="h-1.5 w-[1.5px] bg-[#1C1407]/85" />
          <div className="h-2 w-2.5 rounded-t-[2px] border border-[#6B4710] bg-gradient-to-b from-[#FDE68A] via-[#D97706] to-[#92400E] shadow-sm" />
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
