// Derived from LearnHarness components/graph-canvas.ts (AGPL-3.0, Amos Blomqvist,
// github.com/amosblomqvist/learnharness); see NOTICE.md. One canvas, one draw function
// over plain data: dots with a soft glow per cluster, thin faint edges, tiny labels.
import { LABEL_FONT, neighboursOf, type GraphGeometry } from './force';

export interface GraphColors {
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
}

const DIM_ALPHA = 0.12;
/** Below this zoom only the focused nodes get a label. */
const LABEL_ZOOM = 1.1;

export function clusterColor(cluster: number): string {
  return `hsl(${(cluster * 137.5 + 200) % 360} 75% 64%)`;
}

export function pickNode(geometry: GraphGeometry, worldX: number, worldY: number, slop = 3): string | null {
  // later nodes are drawn on top, so test them first
  for (let i = geometry.nodes.length - 1; i >= 0; i--) {
    const n = geometry.nodes[i];
    if (Math.hypot(worldX - n.x, worldY - n.y) <= n.r + slop) return n.id;
  }
  return null;
}

export function drawGraph(ctx: CanvasRenderingContext2D, w: number, h: number, s: DrawState): void {
  ctx.clearRect(0, 0, w, h);
  ctx.save();
  ctx.translate(s.x, s.y);
  ctx.scale(s.k, s.k);
  const focus = s.hoverId ?? s.selectedId;
  const near = focus ? neighboursOf(focus, s.geometry.segments) : null;
  const dim = (id: string) =>
    (s.reachable !== null && !s.reachable.has(id)) || (s.hoverId !== null && near !== null && !near.has(id));
  const byId = new Map(s.geometry.nodes.map((n) => [n.id, n]));

  ctx.lineCap = 'round';
  ctx.lineWidth = 0.6;
  for (const seg of s.geometry.segments) {
    const lit = near !== null && (seg.from === focus || seg.to === focus);
    ctx.globalAlpha = lit ? 0.8 : dim(seg.from) || dim(seg.to) ? 0.03 : 0.22;
    ctx.strokeStyle = lit ? clusterColor(byId.get(seg.from)?.cluster ?? 0) : s.colors.edge;
    ctx.lineWidth = lit ? 1.2 : 0.6;
    ctx.beginPath();
    ctx.moveTo(seg.x1, seg.y1);
    ctx.lineTo(seg.x2, seg.y2);
    ctx.stroke();
  }

  ctx.font = LABEL_FONT;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'top';
  for (const n of s.geometry.nodes) {
    const color = clusterColor(n.cluster);
    const picked = n.id === s.selectedId;
    ctx.globalAlpha = dim(n.id) ? DIM_ALPHA : 1;
    ctx.shadowColor = color;
    ctx.shadowBlur = (picked || n.id === s.hoverId ? 16 : 8) * s.k;
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.arc(n.x, n.y, picked ? n.r + 1.5 : n.r, 0, Math.PI * 2);
    ctx.fill();
    ctx.shadowBlur = 0;
    if (picked) {
      ctx.strokeStyle = s.colors.selected;
      ctx.lineWidth = 1;
      ctx.stroke();
    }
    if (s.k >= LABEL_ZOOM || (near?.has(n.id) ?? false)) {
      ctx.fillStyle = s.colors.label;
      ctx.fillText(n.label, n.x, n.y + n.r + 2);
    }
  }
  ctx.restore();
}
