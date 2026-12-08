// Derived from LearnHarness components/pan-zoom.ts (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
// Pan/zoom viewport math: fully zoomed out is the fit, wheel zooms to the cursor.

export const ZOOM_MAX = 4;
export const FIT_PAD = 16;
export const FIT_ZOOM_MAX = 1.5;

export interface Viewport {
  zoom: number;
  x: number;
  y: number;
}

export function fitZoomFor(
  box: { w: number; h: number },
  viewport: { w: number; h: number },
): number {
  if (!viewport.w || !viewport.h || box.w === 0) return 1;
  return Math.max(
    0.02,
    Math.min((viewport.w - FIT_PAD) / box.w, (viewport.h - FIT_PAD) / box.h, FIT_ZOOM_MAX),
  );
}

export function fitGraphView(
  box: { w: number; h: number },
  viewport: { w: number; h: number },
  zoom: number,
): Viewport {
  return { zoom, x: (viewport.w - box.w * zoom) / 2, y: (viewport.h - box.h * zoom) / 2 };
}
