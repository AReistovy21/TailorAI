import { percentLabel } from '../lib';

const R = 42;
const CIRC = 2 * Math.PI * R;

/** Donut of the studied share; no programme (percent null) draws a dashed empty ring and the hint. */
export function AreaDonut({ percent, color, emptyText, ariaLabel }: { percent: number | null; color: string; emptyText: string; ariaLabel: string }) {
  return (
    <div className="relative size-32 shrink-0" role="img" aria-label={ariaLabel}>
      <svg viewBox="0 0 100 100" className="size-full -rotate-90">
        <circle cx="50" cy="50" r={R} fill="none" stroke="currentColor" strokeWidth="9" className="text-muted-foreground/20" strokeDasharray={percent === null ? '3 7' : undefined} />
        {percent !== null && percent > 0 ? (
          <circle
            cx="50"
            cy="50"
            r={R}
            fill="none"
            stroke={color}
            strokeWidth="9"
            strokeLinecap="round"
            strokeDasharray={`${(CIRC * percent) / 100} ${CIRC}`}
            className="transition-[stroke-dasharray] duration-500 motion-reduce:transition-none"
          />
        ) : null}
      </svg>
      <div className="absolute inset-0 flex items-center justify-center px-4 text-center">
        {percent === null ? (
          <span className="text-[11px] leading-tight text-muted-foreground">{emptyText}</span>
        ) : (
          <span className="text-2xl font-semibold tabular-nums">{percentLabel(percent)}</span>
        )}
      </div>
    </div>
  );
}
