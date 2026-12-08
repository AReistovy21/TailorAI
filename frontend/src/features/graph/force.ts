// Layout and derived geometry of the knowledge graph. The force simulation follows
// LearnHarness components/graph-canvas.ts + src/core/graph layout (AGPL-3.0, Amos
// Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import {
  forceCenter,
  forceCollide,
  forceLink,
  forceManyBody,
  forceSimulation,
  type SimulationLinkDatum,
  type SimulationNodeDatum,
} from 'd3-force';
import type { ChainRead, NodeRead } from './api';

export interface PlacedNode {
  id: string;
  x: number;
  y: number;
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
}

export const NODE_RADIUS = 7;
const TICKS = 300;

/** Deterministic start on a phyllotaxis spiral so a rebuild never reshuffles the picture. */
export function computeForceLayout(nodes: NodeRead[], chains: ChainRead[]): PlacedNode[] {
  if (nodes.length === 0) return [];
  const ids = new Set(nodes.map((n) => n.id));
  const sim: SimNode[] = nodes.map((n, i) => {
    const r = 18 * Math.sqrt(i + 1);
    const a = i * 2.399963;
    return { id: n.id, x: r * Math.cos(a), y: r * Math.sin(a) };
  });
  const links: SimulationLinkDatum<SimNode>[] = [];
  for (const c of chains) {
    if (!ids.has(c.conclusionId)) continue;
    for (const p of c.premiseIds) {
      if (ids.has(p) && p !== c.conclusionId) links.push({ source: p, target: c.conclusionId });
    }
  }
  const simulation = forceSimulation(sim)
    .force('link', forceLink<SimNode, SimulationLinkDatum<SimNode>>(links).id((d) => d.id).distance(90))
    .force('charge', forceManyBody().strength(-260))
    .force('collide', forceCollide(NODE_RADIUS * 3))
    .force('center', forceCenter(0, 0))
    .stop();
  for (let i = 0; i < TICKS; i++) simulation.tick();
  return sim.map((n) => ({ id: n.id, x: n.x ?? 0, y: n.y ?? 0 }));
}

/**
 * Chain geometry as in the reference: co-premise lines converge headless on a join
 * point, one arrowed line leaves it; a single premise is one ordinary arrow.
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
      out.push({ x1: p.x, y1: p.y, x2: to.x, y2: to.y, arrow: true, chainId: c.id });
      continue;
    }
    const cx = from.reduce((s, p) => s + p.x, 0) / from.length;
    const cy = from.reduce((s, p) => s + p.y, 0) / from.length;
    const jx = cx + (to.x - cx) * 0.55;
    const jy = cy + (to.y - cy) * 0.55;
    for (const p of from) {
      out.push({ x1: p.x, y1: p.y, x2: jx, y2: jy, arrow: false, chainId: c.id });
    }
    out.push({ x1: jx, y1: jy, x2: to.x, y2: to.y, arrow: true, chainId: c.id });
  }
  return out;
}

export function computeGeometry(nodes: NodeRead[], chains: ChainRead[]): GraphGeometry {
  const placed = computeForceLayout(nodes, chains);
  if (placed.length === 0) return { nodes: [], segments: [], width: 0, height: 0 };
  const xs = placed.map((p) => p.x);
  const ys = placed.map((p) => p.y);
  const pad = 60;
  const minX = Math.min(...xs) - pad;
  const minY = Math.min(...ys) - pad;
  const shifted = placed.map((p) => ({ id: p.id, x: p.x - minX, y: p.y - minY }));
  return {
    nodes: shifted,
    segments: deriveSegments(shifted, chains),
    width: Math.max(...xs) + pad - minX,
    height: Math.max(...ys) + pad - minY,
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
