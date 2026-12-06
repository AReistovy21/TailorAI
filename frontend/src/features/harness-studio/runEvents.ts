import type { NodeStatus, RunEvent, RunStatus, Run, WorkflowNode } from './schemas';

export interface NodeView {
  status: NodeStatus;
  iter?: number;
  max?: number;
}

export interface LogEntry {
  seq: number;
  nodeId?: string;
  text: string;
}

export interface ToolApproval {
  nodeId: string;
  plugin: string;
  tool: string;
  args: unknown;
}

export interface RunView {
  status: RunStatus | null;
  nodes: Record<string, NodeView>;
  log: LogEntry[];
  tool: ToolApproval | null;
  lastSeq: number;
}

export type PendingApproval =
  | ({ kind: 'tool' } & ToolApproval)
  | { kind: 'human'; nodeId: string; title: string };

export function initialRunView(): RunView {
  return { status: null, nodes: {}, log: [], tool: null, lastSeq: 0 };
}

const FINISHED: Record<string, RunStatus> = { success: 'succeeded', error: 'failed', cancelled: 'cancelled' };

function withNode(view: RunView, nodeId: string, patch: NodeView): RunView {
  return { ...view, nodes: { ...view.nodes, [nodeId]: { ...view.nodes[nodeId], ...patch } } };
}

function endNode(view: RunView, nodeId: string, status: NodeStatus): RunView {
  const next = withNode(view, nodeId, { status });
  return view.tool?.nodeId === nodeId ? { ...next, tool: null } : next;
}

export function applyEvent(view: RunView, event: RunEvent): RunView {
  if (event.seq <= view.lastSeq) return view; // the stream replays stored events on reconnect
  const base = { ...view, lastSeq: event.seq };
  const id = event.nodeId;
  switch (event.type) {
    case 'run.started':
      return { ...base, status: 'running' };
    case 'node.started':
      return id ? withNode(base, id, { status: 'running' }) : base;
    case 'node.step':
      return id ? withNode(base, id, { status: 'running', iter: event.iter, max: event.max }) : base;
    case 'node.log':
      return { ...base, log: [...base.log, { seq: event.seq, nodeId: id, text: event.message ?? '' }] };
    case 'node.completed':
      return id ? endNode(base, id, 'succeeded') : base;
    case 'node.error':
      return id
        ? { ...endNode(base, id, 'failed'), log: [...base.log, { seq: event.seq, nodeId: id, text: event.message ?? event.code ?? '' }] }
        : base;
    case 'approval.required':
      return id
        ? {
            ...withNode(base, id, { status: 'waiting_input' }),
            tool: { nodeId: id, plugin: event.plugin ?? '', tool: event.tool ?? '', args: event.args },
          }
        : base;
    case 'run.finished':
      return { ...base, status: FINISHED[event.status ?? ''] ?? 'failed', tool: null };
    default:
      return base;
  }
}

// A run response is the truth for the status; the stream only adds detail.
export function applyRun(view: RunView, run: Pick<Run, 'status' | 'nodeStates'>): RunView {
  const nodes = { ...view.nodes };
  for (const s of run.nodeStates) {
    nodes[s.nodeId] = { ...nodes[s.nodeId], status: s.status, ...(s.iter != null ? { iter: s.iter } : {}) };
  }
  return { ...view, status: run.status, nodes };
}

export function pendingApproval(view: RunView, graphNodes: readonly WorkflowNode[]): PendingApproval | null {
  if (view.tool) return { kind: 'tool', ...view.tool };
  // A human node emits no event: it is waiting as soon as it has started.
  const human = graphNodes.find((n) => n.type === 'human' && ['running', 'waiting_input'].includes(view.nodes[n.id]?.status ?? ''));
  return human ? { kind: 'human', nodeId: human.id, title: human.title } : null;
}

export function answered(view: RunView): RunView {
  return { ...view, tool: null };
}
