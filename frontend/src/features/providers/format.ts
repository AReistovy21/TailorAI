import { getLocale, type Language } from '@/lib/i18n';
import type { TranslationDictionary } from '@/lib/i18n/it';

export function calculateCostSoFar(
  uptimeSeconds: number | null,
  hourlyCostUsd: number | null,
): number | null {
  if (
    uptimeSeconds === null ||
    hourlyCostUsd === null ||
    !Number.isFinite(uptimeSeconds) ||
    !Number.isFinite(hourlyCostUsd)
  ) {
    return null;
  }
  return (uptimeSeconds / 3600) * hourlyCostUsd;
}

function formatUsd(amount: number, language: Language): string {
  return new Intl.NumberFormat(getLocale(language), {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(amount);
}

export function formatHourlyCost(
  hourlyCostUsd: number | null,
  language: Language,
  t: TranslationDictionary,
): string | null {
  if (hourlyCostUsd === null || !Number.isFinite(hourlyCostUsd)) {
    return null;
  }
  return `${formatUsd(hourlyCostUsd, language)}${t.providers.table.perHourSuffix}`;
}

export function formatCostSoFar(
  uptimeSeconds: number | null,
  hourlyCostUsd: number | null,
  language: Language,
): string | null {
  const cost = calculateCostSoFar(uptimeSeconds, hourlyCostUsd);
  if (cost === null) {
    return null;
  }
  return formatUsd(cost, language);
}

export function formatUptime(
  uptimeSeconds: number | null,
  t: TranslationDictionary,
): string | null {
  if (uptimeSeconds === null || !Number.isFinite(uptimeSeconds) || uptimeSeconds < 0) {
    return null;
  }
  const totalSeconds = Math.floor(uptimeSeconds);
  const { etaSecondsUnit, etaMinutesUnit, etaHoursUnit } = t.setup.download;
  const minUnit = etaMinutesUnit === 'min' ? 'm' : etaMinutesUnit;

  if (totalSeconds < 60) {
    return `${totalSeconds}${etaSecondsUnit}`;
  }
  if (totalSeconds < 3600) {
    const minutes = Math.floor(totalSeconds / 60);
    return `${minutes}${minUnit}`;
  }
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  return `${hours}${etaHoursUnit} ${minutes}${minUnit}`;
}

export function formatSshCommand(sshHost: string | null): string | null {
  if (!sshHost) {
    return null;
  }
  const trimmed = sshHost.trim();
  if (trimmed.length === 0) {
    return null;
  }
  if (trimmed.startsWith('ssh ')) {
    return trimmed;
  }

  const lastColon = trimmed.lastIndexOf(':');
  if (lastColon > 0) {
    const hostPart = trimmed.slice(0, lastColon);
    const portPart = trimmed.slice(lastColon + 1);
    if (/^\d+$/.test(portPart)) {
      const target = hostPart.includes('@') ? hostPart : `root@${hostPart}`;
      return `ssh ${target} -p ${portPart}`;
    }
  }

  const target = trimmed.includes('@') ? trimmed : `root@${trimmed}`;
  return `ssh ${target}`;
}

export function formatNetworkMbps(networkMbps: number | null): string | null {
  if (networkMbps === null || !Number.isFinite(networkMbps)) {
    return null;
  }
  if (networkMbps >= 1000) {
    const gbps = networkMbps / 1000;
    const formatted = Number.isInteger(gbps) ? String(gbps) : gbps.toFixed(1);
    return `${formatted} Gbps`;
  }
  return `${networkMbps} Mbps`;
}

export function formatNumberValue(value: number, language: Language): string {
  return new Intl.NumberFormat(getLocale(language), {
    maximumFractionDigits: 1,
  }).format(value);
}

export function humanizeAuthField(field: string, t: TranslationDictionary): string {
  const known = t.providers.authFields as Record<string, string>;
  if (Object.prototype.hasOwnProperty.call(known, field)) {
    return known[field]!;
  }
  const spaced = field.replace(/_/g, ' ').trim();
  if (spaced.length === 0) {
    return field;
  }
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}
