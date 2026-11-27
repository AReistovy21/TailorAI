import type { HTMLAttributes, ReactNode } from 'react';
import { cn } from '@/lib/utils';

export const GLASS_PANEL_CLASS = 'quant-glass-panel';
export const GLASS_INSET_CLASS = 'quant-glass-inset';

export interface GlassPanelProps extends HTMLAttributes<HTMLElement> {
  as?: 'section' | 'div';
  children: ReactNode;
}

export function GlassPanel({
  as = 'section',
  className,
  children,
  ...rest
}: GlassPanelProps) {
  const Tag = as;
  return (
    <Tag className={cn(GLASS_PANEL_CLASS, 'p-6', className)} {...rest}>
      {children}
    </Tag>
  );
}
