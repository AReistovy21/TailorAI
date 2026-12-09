// Layout and derived geometry of the knowledge graph. The force simulation follows
// LearnHarness components/graph-canvas.ts + src/core/graph layout (AGPL-3.0, Amos
// Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import {
  forceCollide,
  forceLink,
  forceManyBody,
  forceX,
  forceY,
  forceSimulation,
  type SimulationLinkDatum,
  type SimulationNodeDatum,
} from 'd3-force';
import type { ChainRead, NodeRead } from './api';

export interface PlacedNode {
  id: string;
  /** Box centre. */
  x: number;
  y: number;
  w: number;
  h: number;
  lines: string[];
}

export interface Segment {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  /** Only the segment that enters the conclusion carries an arrowhead. */
  arrow: boolean;
  chainId: string;
}

export interface GraphGeometry {
  nodes: PlacedNode[];
  segments: Segment[];
  width: number;
  height: number;
}

interface SimNode extends SimulationNodeDatum {
  id: string;
  w: number;
  h: number;
  lines: string[];
}

export type Measure = (text: string) => number;

export const BOX_W = 170;
export const LINE_H = 15;
export const BOX_PAD = 9;
export const MAX_LINES = 3;
export const LABEL_FONT = '500 12px "Source Sans 3", system-ui, sans-serif';
const GAP = 14;
const TICKS = 300;

/** Without a canvas (tests, SSR) a 12px label is about 6 world units per character. */
export const estimateMeasure: Measure = (t) => t.length * 6;

/** Greedy word wrap into at most MAX_LINES lines; the last one ends with an ellipsis if cut. */
export function wrapLabel(text: string, maxW: number, measure: Measure): string[] {
  const words = text.trim().split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let cur = '';
  for (const word of words) {
    const joined = cur ? `${cur} ${word}` : word;
    if (measure(joined) <= maxW) {
      cur = joined;
      continue;
    }
    if (cur) lines.push(cur);
    cur = word;
  }
  if (cur) lines.push(cur);
  if (lines.length <= MAX_LINES) {
    return lines.map((l) => ellipsize(l, maxW, measure, false));
  }
  const kept = lines.slice(0, MAX_LINES);
  kept[MAX_LINES - 1] = ellipsize(`${kept[MAX_LINES - 1]} ${lines[MAX_LINES]}`, maxW, measure, true);
  return kept.map((l, i) => (i < MAX_LINES - 1 ? ellipsize(l, maxW, measure, false) : l));
}

function ellipsize(line: string, maxW: number, measure: Measure, force: boolean): string {
  if (!force && measure(line) <= maxW) return line;
  let out = line;
  while (out.length > 1 && measure(`${out}…`) > maxW) out = out.slice(0, -1);
  return `${out.trimEnd()}…`;
}

function boxOf(text: string, measure: Measure) {
  const lines = wrapLabel(text, BOX_W - 2 * BOX_PAD, measure);
  return { lines, w: BOX_W, h: Math.max(1, lines.length) * LINE_H + 2 * BOX_PAD };
}

/** Pushes overlapping boxes apart along the axis of least penetration; keeps GAP between them. */
function separate(nodes: SimNode[]): void {
  for (let pass = 0; pass < 400; pass++) {
    let moved = false;
    for (let i = 0; i < nodes.length; i++) {
      for (let j = i + 1; j < nodes.length; j++) {
        const a = nodes[i];
        const b = nodes[j];
        const dx = (b.x ?? 0) - (a.x ?? 0);
        const dy = (b.y ?? 0) - (a.y ?? 0);
        const ox = (a.w + b.w) / 2 + GAP - Math.abs(dx);
        const oy = (a.h + b.h) / 2 + GAP - Math.abs(dy);
        if (ox <= 0 || oy <= 0) continue;
        moved = true;
        if (ox < oy) {
          const s = (dx || 1) < 0 ? -1 : 1;
          a.x = (a.x ?? 0) - (s * ox) / 2;
          b.x = (b.x ?? 0) + (s * ox) / 2;
        } else {
          const s = (dy || 1) < 0 ? -1 : 1;
          a.y = (a.y ?? 0) - (s * oy) / 2;
          b.y = (b.y ?? 0) + (s * oy) / 2;
        }
      }
    }
    if (!moved) return;
  }
}

/** Deterministic start on a phyllotaxis spiral so a rebuild never reshuffles the picture. */
export function computeForceLayout(
  nodes: NodeRead[],
  chains: ChainRead[],
  measure: Measure = estimateMeasure,
): PlacedNode[] {
  if (nodes.length === 0) return [];
  const ids = new Set(nodes.map((n) => n.id));
  const sim: SimNode[] = nodes.map((n, i) => {
    const r = 60 * Math.sqrt(i + 1);
    const a = i * 2.399963;
    return { id: n.id, ...boxOf(n.text, measure), x: r * Math.cos(a), y: r * Math.sin(a) };
  });
  const links: SimulationLinkDatum<SimNode>[] = [];
  for (const c of chains) {
    if (!ids.has(c.conclusionId)) continue;
    for (const p of c.premiseIds) {
      if (ids.has(p) && p !== c.conclusionId) links.push({ source: p, target: c.conclusionId });
    }
  }
  const simulation = forceSimulation(sim)
    .force('link', forceLink<SimNode, SimulationLinkDatum<SimNode>>(links).id((d) => d.id).distance(230))
    .force('charge', forceManyBody().strength(-500))
    .force('collide', forceCollide<SimNode>((d) => Math.hypot(d.w, d.h) / 2 + 8))
    // weak pull so chain-less nodes stay near the cluster instead of drifting away
    .force('x', forceX(0).strength(0.07))
    .force('y', forceY(0).strength(0.07))
    .stop();
  for (let i = 0; i < TICKS; i++) simulation.tick();
  separate(sim);
  return sim.map((n) => ({ id: n.id, x: n.x ?? 0, y: n.y ?? 0, w: n.w, h: n.h, lines: n.lines }));
}

/** Point where the line from the box centre towards (tx, ty) leaves the box. */
export function edgePoint(n: PlacedNode, tx: number, ty: number): { x: number; y: number } {
  const dx = tx - n.x;
  const dy = ty - n.y;
  if (dx === 0 && dy === 0) return { x: n.x, y: n.y };
  const t = Math.min(dx === 0 ? Infinity : n.w / 2 / Math.abs(dx), dy === 0 ? Infinity : n.h / 2 / Math.abs(dy));
  return { x: n.x + dx * t, y: n.y + dy * t };
}

/**
 * Chain geometry as in the reference: co-premise lines converge headless on a join
 * point, one arrowed line leaves it; a single premise is one ordinary arrow. Lines
 * start and end on the box borders; the arrow always ends on the conclusion.
 */
export function deriveSegments(placed: PlacedNode[], chains: ChainRead[]): Segment[] {
  const at = new Map(placed.map((p) => [p.id, p]));
  const out: Segment[] = [];
  for (const c of chains) {
    const to = at.get(c.conclusionId);
    const from = c.premiseIds.map((id) => at.get(id)).filter((p): p is PlacedNode => !!p);
    if (!to || from.length === 0) continue;
    if (from.length === 1) {
      const [p] = from;
      const a = edgePoint(p, to.x, to.y);
      const b = edgePoint(to, p.x, p.y);
      out.push({ x1: a.x, y1: a.y, x2: b.x, y2: b.y, arrow: true, chainId: c.id });
      continue;
    }
    const cx = from.reduce((s, p) => s + p.x, 0) / from.length;
    const cy = from.reduce((s, p) => s + p.y, 0) / from.length;
    const jx = cx + (to.x - cx) * 0.55;
    const jy = cy + (to.y - cy) * 0.55;
    for (const p of from) {
      const a = edgePoint(p, jx, jy);
      out.push({ x1: a.x, y1: a.y, x2: jx, y2: jy, arrow: false, chainId: c.id });
    }
    const b = edgePoint(to, jx, jy);
    out.push({ x1: jx, y1: jy, x2: b.x, y2: b.y, arrow: true, chainId: c.id });
  }
  return out;
}

export function computeGeometry(
  nodes: NodeRead[],
  chains: ChainRead[],
  measure: Measure = estimateMeasure,
): GraphGeometry {
  const placed = computeForceLayout(nodes, chains, measure);
  if (placed.length === 0) return { nodes: [], segments: [], width: 0, height: 0 };
  const pad = 40;
  const minX = Math.min(...placed.map((p) => p.x - p.w / 2)) - pad;
  const minY = Math.min(...placed.map((p) => p.y - p.h / 2)) - pad;
  const maxX = Math.max(...placed.map((p) => p.x + p.w / 2)) + pad;
  const maxY = Math.max(...placed.map((p) => p.y + p.h / 2)) + pad;
  const shifted = placed.map((p) => ({ ...p, x: p.x - minX, y: p.y - minY }));
  return {
    nodes: shifted,
    segments: deriveSegments(shifted, chains),
    width: maxX - minX,
    height: maxY - minY,
  };
}

/** Nodes linked to `id` through chains in either direction, transitively; includes `id`. */
export function reachableFrom(id: string, chains: ChainRead[]): Set<string> {
  const adj = new Map<string, Set<string>>();
  const link = (a: string, b: string) => {
    if (!adj.has(a)) adj.set(a, new Set());
    adj.get(a)!.add(b);
  };
  for (const c of chains) {
    for (const p of c.premiseIds) {
      link(p, c.conclusionId);
      link(c.conclusionId, p);
    }
  }
  const seen = new Set([id]);
  const queue = [id];
  while (queue.length > 0) {
    const cur = queue.pop()!;
    for (const next of adj.get(cur) ?? []) {
      if (!seen.has(next)) {
        seen.add(next);
        queue.push(next);
      }
    }
  }
  return seen;
}
