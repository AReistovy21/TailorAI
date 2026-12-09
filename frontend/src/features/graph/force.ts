// Layout and derived geometry of the knowledge graph: small dots, one cluster per source
// note, d3-force with a per-cluster anchor so clusters stay apart. The look follows
// LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import {
  forceCollide,
  forceLink,
  forceManyBody,
  forceSimulation,
  forceX,
  forceY,
  type SimulationLinkDatum,
  type SimulationNodeDatum,
} from 'd3-force';
import type { ChainRead, NodeRead } from './api';

export interface PlacedNode {
  id: string;
  x: number;
  y: number;
  /** Dot radius in world units. */
  r: number;
  label: string;
  /** Colour index: same cluster, same colour. */
  cluster: number;
}

export interface Segment {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  chainId: string;
  from: string;
  to: string;
}

export interface GraphGeometry {
  nodes: PlacedNode[];
  segments: Segment[];
  width: number;
  height: number;
}

interface SimNode extends SimulationNodeDatum {
  id: string;
  r: number;
  cluster: number;
}

export const LABEL_FONT = '400 9px "Source Sans 3", system-ui, sans-serif';
const TICKS = 400;
const LABEL_MAX = 24;

export function shortLabel(text: string): string {
  const t = text.trim();
  return t.length > LABEL_MAX ? `${t.slice(0, LABEL_MAX - 1).trimEnd()}…` : t;
}

/** Deterministic: the same graph always gives the same picture. */
export function computeGeometry(nodes: NodeRead[], chains: ChainRead[]): GraphGeometry {
  if (nodes.length === 0) return { nodes: [], segments: [], width: 0, height: 0 };
  const ids = new Set(nodes.map((n) => n.id));
  const clusterOf = new Map<string, number>();
  const keys = new Map<string, number>();
  for (const n of nodes) {
    const key = n.noteIds[0] ?? n.id;
    if (!keys.has(key)) keys.set(key, keys.size);
    clusterOf.set(n.id, keys.get(key)!);
  }
  const groups = keys.size;
  const ring = groups === 1 ? 0 : 130 * Math.sqrt(nodes.length / groups) * 0.9 + 80;
  const anchor = (c: number) => ({
    x: ring * Math.cos((2 * Math.PI * c) / groups),
    y: ring * Math.sin((2 * Math.PI * c) / groups),
  });

  const degree = new Map<string, number>();
  const links: SimulationLinkDatum<SimNode>[] = [];
  const pairs: { chainId: string; from: string; to: string }[] = [];
  for (const c of chains) {
    if (!ids.has(c.conclusionId)) continue;
    for (const p of c.premiseIds) {
      if (!ids.has(p) || p === c.conclusionId) continue;
      links.push({ source: p, target: c.conclusionId });
      pairs.push({ chainId: c.id, from: p, to: c.conclusionId });
      degree.set(p, (degree.get(p) ?? 0) + 1);
      degree.set(c.conclusionId, (degree.get(c.conclusionId) ?? 0) + 1);
    }
  }

  const sim: SimNode[] = nodes.map((n, i) => {
    const a = anchor(clusterOf.get(n.id)!);
    const spiral = 14 * Math.sqrt(i + 1);
    return {
      id: n.id,
      cluster: clusterOf.get(n.id)!,
      r: 2.5 + Math.min(4, (degree.get(n.id) ?? 0) * 0.7),
      x: a.x + spiral * Math.cos(i * 2.399963),
      y: a.y + spiral * Math.sin(i * 2.399963),
    };
  });
  const simulation = forceSimulation(sim)
    .force('link', forceLink<SimNode, SimulationLinkDatum<SimNode>>(links).id((d) => d.id).distance(26).strength(0.5))
    .force('charge', forceManyBody().strength(-28))
    .force('collide', forceCollide<SimNode>((d) => d.r + 6))
    .force('x', forceX<SimNode>((d) => anchor(d.cluster).x).strength(0.12))
    .force('y', forceY<SimNode>((d) => anchor(d.cluster).y).strength(0.12))
    .stop();
  for (let i = 0; i < TICKS; i++) simulation.tick();

  const pad = 60;
  const minX = Math.min(...sim.map((p) => (p.x ?? 0) - p.r)) - pad;
  const minY = Math.min(...sim.map((p) => (p.y ?? 0) - p.r)) - pad;
  const maxX = Math.max(...sim.map((p) => (p.x ?? 0) + p.r)) + pad;
  const maxY = Math.max(...sim.map((p) => (p.y ?? 0) + p.r)) + pad;
  const text = new Map(nodes.map((n) => [n.id, n.text]));
  const placed: PlacedNode[] = sim.map((p) => ({
    id: p.id,
    x: (p.x ?? 0) - minX,
    y: (p.y ?? 0) - minY,
    r: p.r,
    cluster: p.cluster,
    label: shortLabel(text.get(p.id) ?? ''),
  }));
  const at = new Map(placed.map((p) => [p.id, p]));
  const segments: Segment[] = pairs.map((e) => {
    const a = at.get(e.from)!;
    const b = at.get(e.to)!;
    return { x1: a.x, y1: a.y, x2: b.x, y2: b.y, ...e };
  });
  return { nodes: placed, segments, width: maxX - minX, height: maxY - minY };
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

/** Direct neighbours of `id` (one chain step), includes `id`: what hover highlights. */
export function neighboursOf(id: string, segments: Segment[]): Set<string> {
  const out = new Set([id]);
  for (const s of segments) {
    if (s.from === id) out.add(s.to);
    if (s.to === id) out.add(s.from);
  }
  return out;
}
