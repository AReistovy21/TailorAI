import { describe, expect, it } from 'vitest';
import { DEFAULT_WIDTH, MIN_WIDTH, PANEL_WIDTH_KEY, clampWidth, isNarrow, loadWidth, maxWidth, saveWidth, widthForKey } from './panel-width';

const store = (init: Record<string, string> = {}) => {
  const data = { ...init };
  return { getItem: (k: string) => data[k] ?? null, setItem: (k: string, v: string) => void (data[k] = v), data };
};

describe('panel width', () => {
  it('clamps between 22rem and 70% of the viewport', () => {
    expect(clampWidth(100, 1600)).toBe(MIN_WIDTH);
    expect(clampWidth(5000, 1600)).toBe(1120);
    expect(clampWidth(600, 1600)).toBe(600);
    expect(clampWidth(Number.NaN, 1600)).toBe(DEFAULT_WIDTH);
  });

  it('keeps 24rem for the chat inside a narrower container', () => {
    expect(maxWidth(1600, 900)).toBe(900 - 384);
    expect(maxWidth(800, 400)).toBe(MIN_WIDTH);
  });

  it('resizes by keyboard: left widens, shift is bigger, Home/End jump', () => {
    expect(widthForKey('ArrowLeft', false, 500, 1600)).toBe(524);
    expect(widthForKey('ArrowRight', false, 500, 1600)).toBe(476);
    expect(widthForKey('ArrowLeft', true, 500, 1600)).toBe(596);
    expect(widthForKey('Home', false, 500, 1600)).toBe(MIN_WIDTH);
    expect(widthForKey('End', false, 500, 1600)).toBe(1120);
    expect(widthForKey('ArrowRight', false, MIN_WIDTH, 1600)).toBe(MIN_WIDTH);
    expect(widthForKey('a', false, 500, 1600)).toBeNull();
  });

  it('persists, clamps on load and falls back to the default', () => {
    const s = store();
    expect(loadWidth(s, 1600)).toBe(DEFAULT_WIDTH);
    saveWidth(s, 640.4);
    expect(s.data[PANEL_WIDTH_KEY]).toBe('640');
    expect(loadWidth(s, 1600)).toBe(640);
    expect(loadWidth(s, 800)).toBe(416);
    expect(loadWidth(store({ [PANEL_WIDTH_KEY]: 'junk' }), 1600)).toBe(DEFAULT_WIDTH);
  });

  it('hides the handle below the md breakpoint', () => {
    expect(isNarrow(767)).toBe(true);
    expect(isNarrow(768)).toBe(false);
  });
});
