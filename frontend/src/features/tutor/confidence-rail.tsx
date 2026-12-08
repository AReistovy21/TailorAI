// Derived from LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness) components/confidence-rail.tsx; see NOTICE.md.
import type { CSSProperties } from 'react';
import { cn } from '@/lib/utils';

/** The six confidence stops (percent) and the default one (50, a coin flip). */
export const CONFIDENCE_STOPS: readonly number[] = [0, 30, 50, 70, 90, 100];
export const DEFAULT_CONFIDENCE_INDEX = 2;

/** The six-step ramp, 0 red to 100 emerald, indexed by stop. */
export const CONFIDENCE_COLORS: readonly string[] = ['#ef4444', '#f97316', '#eab308', '#84cc16', '#22c55e', '#10b981'];

const RAIL_TICK = 'color-mix(in oklab, var(--foreground) 35%, transparent)';

/** The rail's paint for a stop value (0-100): solid ticks under the fill, on the empty side only. */
export function confidenceRailStyle(value: number): CSSProperties {
  const color = CONFIDENCE_COLORS[CONFIDENCE_STOPS.indexOf(value)] ?? CONFIDENCE_COLORS[DEFAULT_CONFIDENCE_INDEX]!;
  return {
    backgroundColor: 'var(--background)',
    backgroundImage: [
      `linear-gradient(90deg, ${color} 0%, ${color} ${value}%, transparent ${value}%, transparent 100%)`,
      ...[30, 50, 70, 90].map(() => `linear-gradient(90deg, ${RAIL_TICK}, ${RAIL_TICK})`),
    ].join(', '),
    backgroundSize: ['100% 100%', '1px 100%', '1px 100%', '1px 100%', '1px 100%'].join(', '),
    backgroundPosition: ['0 0', ...[30, 50, 70, 90].map((p) => `${p}% 0`)].join(', '),
    backgroundRepeat: 'no-repeat',
  };
}

/** The static rail: the slider's look with the disc removed (a record, not a control). */
export function ConfidenceRail({ value, className }: { value: number; className?: string }) {
  return (
    <div
      aria-hidden
      data-testid="confidence-rail"
      className={cn('h-1.5 w-full rounded-full border border-border', className)}
      style={confidenceRailStyle(value)}
    />
  );
}
