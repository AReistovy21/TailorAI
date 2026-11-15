import { cn } from '@/lib/utils';

export interface ProgressProps {
  value: number;
  label: string;
  indicatorClassName?: string;
  className?: string;
}

export function Progress({ value, label, indicatorClassName, className }: ProgressProps) {
  const clamped = Math.min(100, Math.max(0, Math.round(value)));

  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={clamped}
      className={cn(
        'relative h-2 w-full overflow-hidden rounded-full border border-border-subtle bg-elevated',
        className,
      )}
    >
      <div
        className={cn(
          'h-full w-full origin-left bg-suite-primary transition-transform duration-300 ease-out motion-reduce:transition-none',
          indicatorClassName,
        )}
        style={{ transform: `scaleX(${clamped / 100})` }}
      />
    </div>
  );
}
