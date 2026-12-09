// Derived from LearnHarness components/graph-canvas.ts (AGPL-3.0, Amos Blomqvist,
// github.com/amosblomqvist/learnharness); see NOTICE.md. One canvas, one draw function
// over plain data: edges with arrowheads, text boxes, hover and selection highlight.
import { BOX_PAD, LABEL_FONT, LINE_H, type GraphGeometry, type PlacedNode } from './force';

export interface GraphColors {
  box: string;
  border: string;
  edge: string;
  label: string;
  selected: string;
}

export interface DrawState {
  geometry: GraphGeometry;
  colors: GraphColors;
  /** Camera: screen = world * k + [x, y]. */
  k: number;
  x: number;
  y: number;
  selectedId: string | null;
  hoverId: string | null;
  /** Nodes kept at full strength while a node is selected; null = no selection. */
  reachable: Set<string> | null;
  /** Chains outside the selection, drawn faint. */
  dimmedChains: Set<string> | null;
}

const DIM_ALPHA = 0.18;
const ARROW = 12;
const RADIUS = 7;

export function pickNode(geometry: GraphGeometry, worldX: number, worldY: number): string | null {
  // later nodes are drawn on top, so test them first
  for (let i = geometry.nodes.length - 1; i >= 0; i--) {
    const n = geometry.nodes[i];
    if (Math.abs(worldX - n.x) <= n.w / 2 && Math.abs(worldY - n.y) <= n.h / 2) return n.id;
  }
  return null;
}

function box(ctx: CanvasRenderingContext2D, n: PlacedNode): void {
  ctx.beginPath();
  ctx.roundRect(n.x - n.w / 2, n.y - n.h / 2, n.w, n.h, RADIUS);
}

export function drawGraph(ctx: CanvasRenderingContext2D, w: number, h: number, s: DrawState): void {
  ctx.clearRect(0, 0, w, h);
  ctx.save();
  ctx.translate(s.x, s.y);
  ctx.scale(s.k, s.k);
  const dim = (id: string) => s.reachable !== null && !s.reachable.has(id);

  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  ctx.lineWidth = 1.8;
  for (const seg of s.geometry.segments) {
    const faded = s.dimmedChains?.has(seg.chainId) ?? false;
    ctx.globalAlpha = faded ? DIM_ALPHA : 0.9;
    ctx.strokeStyle = s.colors.edge;
    ctx.fillStyle = s.colors.edge;
    const angle = Math.atan2(seg.y2 - seg.y1, seg.x2 - seg.x1);
    // the line stops at the arrow base so the head is not covered by the stroke
    const end = seg.arrow ? ARROW * 0.8 : 0;
    ctx.beginPath();
    ctx.moveTo(seg.x1, seg.y1);
    ctx.lineTo(seg.x2 - Math.cos(angle) * end, seg.y2 - Math.sin(angle) * end);
    ctx.stroke();
    if (seg.arrow) {
      ctx.beginPath();
      ctx.moveTo(seg.x2, seg.y2);
      ctx.lineTo(seg.x2 - Math.cos(angle - 0.4) * ARROW, seg.y2 - Math.sin(angle - 0.4) * ARROW);
      ctx.lineTo(seg.x2 - Math.cos(angle + 0.4) * ARROW, seg.y2 - Math.sin(angle + 0.4) * ARROW);
      ctx.closePath();
      ctx.fill();
    }
  }

  ctx.font = LABEL_FONT;
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';
  for (const n of s.geometry.nodes) {
    const picked = n.id === s.selectedId;
    ctx.globalAlpha = dim(n.id) ? DIM_ALPHA : 1;
    box(ctx, n);
    ctx.fillStyle = s.colors.box;
    ctx.fill();
    ctx.lineWidth = picked ? 2.5 : 1;
    ctx.strokeStyle = picked ? s.colors.selected : n.id === s.hoverId ? s.colors.label : s.colors.border;
    ctx.stroke();
    ctx.fillStyle = s.colors.label;
    n.lines.forEach((line, i) => {
      ctx.fillText(line, n.x - n.w / 2 + BOX_PAD, n.y - n.h / 2 + BOX_PAD + LINE_H * (i + 0.5));
    });
  }
  ctx.restore();
}
