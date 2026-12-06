import type { Edge, Node } from '@xyflow/react';
import type { NodeStatus, NodeType, WorkflowGraph, WorkflowNode } from './schemas';

export const STUDIO_NODE = 'studio';
const STEP_X = 260;
const STEP_Y = 130;

export interface StudioNodeData extends Record<string, unknown> {
  node: WorkflowNode;
  status?: NodeStatus;
  iter?: number;
  max?: number;
}
export type StudioFlowNode = Node<StudioNodeData, typeof STUDIO_NODE>;

// Source handles of nodes that pick an edge by label.
export const BRANCH_HANDLES: Partial<Record<NodeType, readonly string[]>> = {
  router: ['true', 'false'],
  loop: ['body', 'exit'],
};

// Palette order of the core nodes ("tool" nodes come from plugins).
export const CORE_NODE_TYPES: readonly NodeType[] = ['trigger', 'agent', 'router', 'loop', 'merge', 'human'];

interface Position {
  x: number;
  y: number;
}

function positionOf(node: WorkflowNode): Position | null {
  const raw = node.config.position;
  if (typeof raw !== 'object' || raw === null) return null;
  const { x, y } = raw as Record<string, unknown>; // config is free-form JSON from the API
  return typeof x === 'number' && typeof y === 'number' ? { x, y } : null;
}

function defaultConfig(type: NodeType, id: string): Record<string, unknown> {
  switch (type) {
    case 'agent':
      return { task: 'Complete the task.' };
    case 'router':
      return { expression: 'True' };
    case 'loop':
      return { maxIterations: 3, exit: `loops.${id}.iter >= 3` };
    default:
      return {};
  }
}

export function defaultGraph(): WorkflowGraph {
  return addNode({ nodes: [], edges: [] }, 'trigger');
}

export interface PluginNodeOptions {
  pluginId: string;
  tool: string;
  title: string;
}

export function addNode(graph: WorkflowGraph, type: NodeType, plugin?: PluginNodeOptions): WorkflowGraph {
  const used = new Set(graph.nodes.map((n) => n.id));
  let k = 1;
  while (used.has(`${type}_${k}`)) k += 1;
  const id = `${type}_${k}`;
  const index = graph.nodes.length;
  const config: Record<string, unknown> = plugin
    ? { pluginId: plugin.pluginId, tool: plugin.tool, args: {} }
    : defaultConfig(type, id);
  config.position = { x: (index % 4) * STEP_X, y: Math.floor(index / 4) * STEP_Y };
  const node: WorkflowNode = { id, type, title: plugin?.title ?? '', config, files: [], onError: 'fail' };
  return { ...graph, nodes: [...graph.nodes, node] };
}

// Nodes saved without a position are laid out by depth, left to right.
function layout(graph: WorkflowGraph): Map<string, Position> {
  const depth = new Map(graph.nodes.map((n) => [n.id, 0]));
  for (let pass = 0; pass < graph.nodes.length; pass += 1) {
    for (const edge of graph.edges) {
      depth.set(edge.target, Math.max(depth.get(edge.target) ?? 0, (depth.get(edge.source) ?? 0) + 1));
    }
  }
  const rows = new Map<number, number>();
  const result = new Map<string, Position>();
  for (const node of graph.nodes) {
    const d = depth.get(node.id) ?? 0;
    const row = rows.get(d) ?? 0;
    rows.set(d, row + 1);
    result.set(node.id, { x: d * STEP_X, y: row * STEP_Y });
  }
  return result;
}

export function toFlow(graph: WorkflowGraph): { nodes: StudioFlowNode[]; edges: Edge[] } {
  const auto = layout(graph);
  const nodes = graph.nodes.map<StudioFlowNode>((node) => ({
    id: node.id,
    type: STUDIO_NODE,
    position: positionOf(node) ?? auto.get(node.id) ?? { x: 0, y: 0 },
    data: { node },
  }));
  const edges = graph.edges.map<Edge>((edge, i) => ({
    id: `e${i}-${edge.source}-${edge.target}`,
    source: edge.source,
    target: edge.target,
    sourceHandle: edge.label ?? null,
  }));
  return { nodes, edges };
}

export function fromFlow(nodes: readonly StudioFlowNode[], edges: readonly Edge[]): WorkflowGraph {
  return {
    nodes: nodes.map((n) => ({
      ...n.data.node,
      config: { ...n.data.node.config, position: { x: Math.round(n.position.x), y: Math.round(n.position.y) } },
    })),
    edges: edges.map((e) => ({ source: e.source, target: e.target, label: e.sourceHandle ?? null })),
  };
}
