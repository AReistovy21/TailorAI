import type { HTMLAttributes } from 'react';
import { cn } from '@/lib/utils';

export type BadgeVariant = 'neutral' | 'info' | 'success' | 'warning' | 'danger';

const VARIANT_CLASSES: Record<BadgeVariant, string> = {
  neutral: 'border-borderSubtle bg-elevated text-slate-300',
  info: 'border-statusInfo/30 bg-statusInfo/10 text-statusInfo',
  success: 'border-statusSuccess/30 bg-statusSuccess/10 text-statusSuccess',
  warning: 'border-statusWarning/30 bg-statusWarning/10 text-statusWarning',
  danger: 'border-statusDanger/30 bg-statusDanger/10 text-statusDanger',
};

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
}

export function Badge({ className, variant = 'neutral', ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium',
        VARIANT_CLASSES[variant],
        className,
      )}
      {...props}
    />
  );
}
