import type { BadgeVariant } from '@/components/ui/badge';
import type { BandwidthSource } from './schemas';

const BYTES_PER_GIB = 1024 ** 3;
const BYTES_PER_MIB = 1024 ** 2;
const BYTES_PER_KIB = 1024;
const MIB_PER_GIB = 1024;

const decimalFormatter = new Intl.NumberFormat('it-IT', {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});

const integerFormatter = new Intl.NumberFormat('it-IT', {
  maximumFractionDigits: 0,
});

export function formatBytes(bytes: number): string {
  if (bytes >= BYTES_PER_GIB) {
    return `${decimalFormatter.format(bytes / BYTES_PER_GIB)} GiB`;
  }
  if (bytes >= BYTES_PER_MIB) {
    return `${decimalFormatter.format(bytes / BYTES_PER_MIB)} MiB`;
  }
  if (bytes >= BYTES_PER_KIB) {
    return `${integerFormatter.format(Math.round(bytes / BYTES_PER_KIB))} KiB`;
  }
  return `${integerFormatter.format(bytes)} B`;
}

export function formatMb(mb: number): string {
  if (mb >= MIB_PER_GIB) {
    return `${decimalFormatter.format(mb / MIB_PER_GIB)} GiB`;
  }
  return `${integerFormatter.format(mb)} MiB`;
}

export function formatBandwidth(gbs: number | null | undefined): string {
  if (gbs === null || gbs === undefined) {
    return 'Non disponibile';
  }
  return `${decimalFormatter.format(gbs)} GB/s`;
}

export interface BandwidthSourceMeta {
  label: string;
  variant: BadgeVariant;
}

export function describeBandwidthSource(
  source: BandwidthSource | null | undefined,
): BandwidthSourceMeta {
  switch (source) {
    case 'measured':
      return { label: 'Misurata (inferenza reale)', variant: 'success' };
    case 'benchmark':
      return { label: 'Stimata (benchmark)', variant: 'info' };
    case 'lookup':
      return { label: 'Stimata (tabella GPU)', variant: 'warning' };
    default:
      return { label: 'Non disponibile', variant: 'neutral' };
  }
}
