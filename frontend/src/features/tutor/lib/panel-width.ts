// Pure logic of the resizable side panel (plan, progress, report): limits, keyboard steps, persistence.
export const PANEL_WIDTH_KEY = 'tailorai.tutor.panelWidth';
export const DEFAULT_WIDTH = 416; // 26rem
export const MIN_WIDTH = 352; // 22rem
export const MIN_CHAT_WIDTH = 384; // 24rem the chat keeps
export const NARROW_BREAKPOINT = 768; // below it the panel is full-width and has no handle
export const KEY_STEP = 24;
export const KEY_STEP_SHIFT = 96;

/** Largest allowed width: 70% of the viewport, leaving the chat its minimum; never below MIN_WIDTH. */
export function maxWidth(viewport: number, container: number = viewport): number {
  return Math.max(MIN_WIDTH, Math.min(Math.floor(viewport * 0.7), container - MIN_CHAT_WIDTH));
}

export function clampWidth(width: number, viewport: number, container: number = viewport): number {
  if (!Number.isFinite(width)) return Math.min(DEFAULT_WIDTH, maxWidth(viewport, container));
  return Math.round(Math.min(Math.max(width, MIN_WIDTH), maxWidth(viewport, container)));
}

/** New width for a key press, or null when the key does nothing. */
export function widthForKey(key: string, shift: boolean, width: number, viewport: number, container: number = viewport): number | null {
  const step = shift ? KEY_STEP_SHIFT : KEY_STEP;
  if (key === 'ArrowLeft') return clampWidth(width + step, viewport, container); // the handle is on the left edge: left widens
  if (key === 'ArrowRight') return clampWidth(width - step, viewport, container);
  if (key === 'Home') return MIN_WIDTH;
  if (key === 'End') return maxWidth(viewport, container);
  return null;
}

export function loadWidth(storage: Pick<Storage, 'getItem'>, viewport: number, container: number = viewport): number {
  const raw = storage.getItem(PANEL_WIDTH_KEY);
  return clampWidth(raw === null ? DEFAULT_WIDTH : Number(raw), viewport, container);
}

export function saveWidth(storage: Pick<Storage, 'setItem'>, width: number): void {
  storage.setItem(PANEL_WIDTH_KEY, String(Math.round(width)));
}

export const isNarrow = (viewport: number): boolean => viewport < NARROW_BREAKPOINT;
