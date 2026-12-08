// Derived from LearnHarness components/graph-canvas.ts (AGPL-3.0, Amos Blomqvist,
// github.com/amosblomqvist/learnharness); see NOTICE.md. One canvas, one draw function
// over plain data: edges, discs, zoom-gated labels, hover halo, selection highlight.
import type { GraphGeometry } from './force';
import { NODE_RADIUS } from './force';

export interface GraphColors {
  node: string;
  edge: string;
  label: string;
  selected: string;
}

export interface DrawState {
  geometry: GraphGeometry;
  labels: Map<string, string>;
  colors: GraphColors;
  /** Camera: screen = world * k + [x, y]. */
  k: number;
  x: number;
  y: number;
  /** Zoom at which the whole graph fits; labels fade in above it. */
  fitK: number;
  selectedId: string | null;
  hoverId: string | null;
  /** Nodes kept at full strength while a node is selected; null = no selection. */
  reachable: Set<string> | null;
  /** Chains outside the selection, drawn faint. */
  dimmedChains: Set<string> | null;
}

const LABEL_MAX_CHARS = 38;
const DIM_ALPHA = 0.16;
const ARROW = 7;

export function shortLabel(text: string): string {
  const t = text.trim().replace(/\s+/g, ' ');
  return t.length > LABEL_MAX_CHARS ? `${t.slice(0, LABEL_MAX_CHARS - 1)}…` : t;
}

/** Labels fade in as you zoom in: invisible at the fit, solid at 2.2x of it. */
export function labelAlpha(k: number, fitK: number): number {
  const ratio = k / fitK;
  return Math.min(1, Math.max(0, (ratio - 1.2) / 1));
}

export function pickNode(
  geometry: GraphGeometry,
  worldX: number,
  worldY: number,
  k: number,
): string | null {
  const reach = NODE_RADIUS + 10 / k;
  let best: string | null = null;
  let bestD = reach * reach;
  for (const n of geometry.nodes) {
    const d = (n.x - worldX) ** 2 + (n.y - worldY) ** 2;
    if (d <= bestD) {
      bestD = d;
      best = n.id;
    }
  }
  return best;
}

export function drawGraph(ctx: CanvasRenderingContext2D, w: number, h: number, s: DrawState): void {
  ctx.clearRect(0, 0, w, h);
  ctx.save();
  ctx.translate(s.x, s.y);
  ctx.scale(s.k, s.k);
  const dim = (id: string) => s.reachable !== null && !s.reachable.has(id);

  ctx.lineCap = 'round';
  ctx.lineWidth = 1.2 / s.k;
  for (const seg of s.geometry.segments) {
    const faded = s.dimmedChains?.has(seg.chainId) ?? false;
    ctx.globalAlpha = faded ? DIM_ALPHA : 0.8;
    ctx.strokeStyle = s.colors.edge;
    ctx.fillStyle = s.colors.edge;
    const angle = Math.atan2(seg.y2 - seg.y1, seg.x2 - seg.x1);
    const end = seg.arrow ? NODE_RADIUS + 1 : 0;
    const ex = seg.x2 - Math.cos(angle) * end;
    const ey = seg.y2 - Math.sin(angle) * end;
    ctx.beginPath();
    ctx.moveTo(seg.x1, seg.y1);
    ctx.lineTo(ex, ey);
    ctx.stroke();
    if (seg.arrow) {
      const a = ARROW / Math.sqrt(s.k);
      ctx.beginPath();
      ctx.moveTo(ex, ey);
      ctx.lineTo(ex - Math.cos(angle - 0.4) * a, ey - Math.sin(angle - 0.4) * a);
      ctx.lineTo(ex - Math.cos(angle + 0.4) * a, ey - Math.sin(angle + 0.4) * a);
      ctx.closePath();
      ctx.fill();
    }
  }

  for (const n of s.geometry.nodes) {
    ctx.globalAlpha = dim(n.id) ? DIM_ALPHA : 1;
    const picked = n.id === s.selectedId;
    if (picked || n.id === s.hoverId) {
      ctx.fillStyle = picked ? s.colors.selected : s.colors.node;
      ctx.globalAlpha *= 0.3;
      ctx.beginPath();
      ctx.arc(n.x, n.y, NODE_RADIUS * 1.7, 0, Math.PI * 2);
      ctx.fill();
      ctx.globalAlpha = dim(n.id) ? DIM_ALPHA : 1;
    }
    ctx.fillStyle = picked ? s.colors.selected : s.colors.node;
    ctx.beginPath();
    ctx.arc(n.x, n.y, NODE_RADIUS, 0, Math.PI * 2);
    ctx.fill();
  }

  const fade = labelAlpha(s.k, s.fitK);
  ctx.textAlign = 'center';
  ctx.textBaseline = 'top';
  ctx.font = '500 12px "Source Sans 3", system-ui, sans-serif';
  ctx.fillStyle = s.colors.label;
  for (const n of s.geometry.nodes) {
    const hovered = n.id === s.hoverId || n.id === s.selectedId;
    const alpha = Math.max(fade, hovered ? 1 : 0);
    if (alpha <= 0.01) continue;
    ctx.globalAlpha = alpha * (dim(n.id) ? DIM_ALPHA : 1);
    ctx.fillText(shortLabel(s.labels.get(n.id) ?? ''), n.x, n.y + NODE_RADIUS + 3);
  }
  ctx.restore();
}
