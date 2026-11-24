import { describe, expect, it } from 'vitest';
import { en } from '@/lib/i18n/en';
import { it as itDict } from '@/lib/i18n/it';
import {
  calculateCostSoFar,
  formatCostSoFar,
  formatHourlyCost,
  formatNetworkMbps,
  formatSshCommand,
  formatUptime,
  humanizeAuthField,
} from './format';

describe('providers format helpers (P11.8g)', () => {
  it('computes cost so far only when both uptimeSeconds and hourlyCostUsd are present', () => {
    expect(calculateCostSoFar(null, 1.64)).toBeNull();
    expect(calculateCostSoFar(4800, null)).toBeNull();
    expect(calculateCostSoFar(null, null)).toBeNull();
    expect(calculateCostSoFar(4800, 1.64)).toBeCloseTo(2.186666, 4);
    expect(calculateCostSoFar(0, 1.64)).toBe(0);
  });

  it('formats cost so far and hourly cost with Intl and omits when null', () => {
    expect(formatCostSoFar(null, 1.64, 'en')).toBeNull();
    expect(formatCostSoFar(4800, null, 'en')).toBeNull();
    expect(formatCostSoFar(4800, 1.64, 'en')).toBe('$2.19');
    expect(formatHourlyCost(null, 'en', en)).toBeNull();
    expect(formatHourlyCost(1.64, 'en', en)).toBe('$1.64/hr');
    expect(formatHourlyCost(1.64, 'it', itDict)).toContain('/ora');
  });

  it('formats uptime cleanly and returns null when null', () => {
    expect(formatUptime(null, en)).toBeNull();
    expect(formatUptime(45, en)).toBe('45s');
    expect(formatUptime(720, en)).toBe('12m');
    expect(formatUptime(4800, en)).toBe('1h 20m');
  });

  it('builds SSH command from sshHost and returns null when missing', () => {
    expect(formatSshCommand(null)).toBeNull();
    expect(formatSshCommand('')).toBeNull();
    expect(formatSshCommand('194.68.245.12:22022')).toBe('ssh root@194.68.245.12 -p 22022');
    expect(formatSshCommand('ubuntu@10.0.0.5:2222')).toBe('ssh ubuntu@10.0.0.5 -p 2222');
    expect(formatSshCommand('194.68.245.12')).toBe('ssh root@194.68.245.12');
    expect(formatSshCommand('ssh root@1.2.3.4 -p 22')).toBe('ssh root@1.2.3.4 -p 22');
  });

  it('formats network speed and auth field labels', () => {
    expect(formatNetworkMbps(null)).toBeNull();
    expect(formatNetworkMbps(500)).toBe('500 Mbps');
    expect(formatNetworkMbps(4000)).toBe('4 Gbps');
    expect(humanizeAuthField('api_key', en)).toBe('API key');
    expect(humanizeAuthField('token_id', en)).toBe('Token ID');
    expect(humanizeAuthField('token_secret', en)).toBe('Token secret');
    expect(humanizeAuthField('workspace_org', en)).toBe('Workspace org');
  });
});
