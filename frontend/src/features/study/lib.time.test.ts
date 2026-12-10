import { describe, expect, it } from 'vitest';
import { formatTimeInput, isValidTime, shiftTime } from './lib';

describe('time field', () => {
  it('formats digits as they are typed', () => {
    expect(formatTimeInput('1')).toBe('1');
    expect(formatTimeInput('18')).toBe('18');
    expect(formatTimeInput('183')).toBe('18:3');
    expect(formatTimeInput('830')).toBe('08:30');
    expect(formatTimeInput('1830')).toBe('18:30');
    expect(formatTimeInput('18:30')).toBe('18:30');
    expect(formatTimeInput('18305')).toBe('18:30');
    expect(formatTimeInput('ab')).toBe('');
  });
  it('validates', () => {
    expect(['18:30', '00:00', '23:59'].every(isValidTime)).toBe(true);
    expect(['24:00', '18:60', '1:30', '18', ''].some(isValidTime)).toBe(false);
  });
  it('shifts and wraps', () => {
    expect(shiftTime('18:30', 5)).toBe('18:35');
    expect(shiftTime('23:55', 10)).toBe('00:05');
    expect(shiftTime('00:05', -10)).toBe('23:55');
    expect(shiftTime('', 60)).toBe('10:00');
  });
});
