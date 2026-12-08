import type { ChainRead, NodeRead } from './api';

export const NODE_WIDTH = 220;
export const NODE_HEIGHT = 76;
const LAYER_GAP = 100;
const ROW_GAP = 28;
const PADDING = 32;

export interface PositionedNode {
  node: NodeRead;
  layer: number;
  x: number;
  y: number;
}

export interface PositionedEdge {
  id: string;
  chain: ChainRead;
  premiseId: string;
  conclusionId: string;
  path: string;
}

export interface GraphLayout {
  nodes: PositionedNode[];
  edges: PositionedEdge[];
  width: number;
  height: number;
}

export function computeLayeredLayout(nodes: NodeRead[], chains: ChainRead[]): GraphLayout {
  if (nodes.length === 0) {
    return { nodes: [], edges: [], width: 400, height: 200 };
  }

  const nodeIds = new Set(nodes.map((n) => n.id));
  const parents = new Map<string, string[]>();
  for (const id of nodeIds) {
    parents.set(id, []);
  }
  for (const chain of chains) {
    if (!nodeIds.has(chain.conclusionId)) continue;
    const list = parents.get(chain.conclusionId);
    if (!list) continue;
    for (const pId of chain.premiseIds) {
      if (nodeIds.has(pId) && pId !== chain.conclusionId) {
        list.push(pId);
      }
    }
  }

  const layers = new Map<string, number>();
  const visiting = new Set<string>();

  const getLayer = (id: string): number => {
    const cached = layers.get(id);
    if (cached !== undefined) return cached;
    if (visiting.has(id)) return 0;

    visiting.add(id);
    let maxParentLayer = -1;
    for (const pId of parents.get(id) ?? []) {
      const pLayer = getLayer(pId);
      if (pLayer > maxParentLayer) {
        maxParentLayer = pLayer;
      }
    }
    visiting.delete(id);

    const layer = maxParentLayer + 1;
    layers.set(id, layer);
    return layer;
  };

  for (const node of nodes) {
    getLayer(node.id);
  }

  const buckets = new Map<number, NodeRead[]>();
  let maxLayer = 0;
  for (const node of nodes) {
    const layer = layers.get(node.id) ?? 0;
    if (layer > maxLayer) maxLayer = layer;
    const bucket = buckets.get(layer) ?? [];
    bucket.push(node);
    buckets.set(layer, bucket);
  }

  let maxRows = 1;
  const positionedById = new Map<string, PositionedNode>();
  const positionedNodes: PositionedNode[] = [];

  for (let layer = 0; layer <= maxLayer; layer += 1) {
    const bucket = buckets.get(layer) ?? [];
    if (bucket.length > maxRows) maxRows = bucket.length;
    bucket.forEach((node, row) => {
      const x = PADDING + layer * (NODE_WIDTH + LAYER_GAP);
      const y = PADDING + row * (NODE_HEIGHT + ROW_GAP);
      const positioned: PositionedNode = { node, layer, x, y };
      positionedById.set(node.id, positioned);
      positionedNodes.push(positioned);
    });
  }

  const edges: PositionedEdge[] = [];
  for (const chain of chains) {
    const target = positionedById.get(chain.conclusionId);
    if (!target) continue;
    for (const premiseId of chain.premiseIds) {
      const source = positionedById.get(premiseId);
      if (!source) continue;

      const x1 = source.x + NODE_WIDTH;
      const y1 = source.y + NODE_HEIGHT / 2;
      const x2 = target.x;
      const y2 = target.y + NODE_HEIGHT / 2;
      const dx = Math.max(40, Math.abs(x2 - x1) * 0.5);
      const path = `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`;

      edges.push({
        id: `${chain.id}:${premiseId}:${chain.conclusionId}`,
        chain,
        premiseId,
        conclusionId: chain.conclusionId,
        path,
      });
    }
  }

  const width = Math.max(480, PADDING * 2 + (maxLayer + 1) * NODE_WIDTH + maxLayer * LAYER_GAP);
  const height = Math.max(240, PADDING * 2 + maxRows * NODE_HEIGHT + (maxRows - 1) * ROW_GAP);

  return { nodes: positionedNodes, edges, width, height };
}
