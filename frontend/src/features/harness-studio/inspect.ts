import type { NodeStatus, RunEvent, WorkflowNode } from './schemas';
import type { RunView } from './runEvents';

const last = <T,>(items: readonly T[]): T | undefined => items[items.length - 1];

export interface Inspection {
  durationMs?: number;
  error: { code?: string; message?: string } | null;
  hasOutput: boolean;
  output: unknown;
  logs: string[];
  steps: number[];
  max?: number;
  approval: { plugin?: string; tool?: string; args: unknown; decision: 'pending' | 'approved' | 'rejected' } | null;
  files: string[];
}

export type StepState = 'succeeded' | 'running' | 'failed' | 'pending';

// Everything is read from the run events of one node; nothing is invented.
export function inspectNode(view: RunView, node: WorkflowNode): Inspection {
  const mine = view.events.filter((e: RunEvent) => e.nodeId === node.id);
  const of = (type: string) => mine.filter((e) => e.type === type);
  const started = of('node.started')[0];
  const ended = last(of('node.completed')) ?? last(of('node.error'));
  const completed = last(of('node.completed'));
  const failed = last(of('node.error'));
  const startMs = started ? Date.parse(started.at) : NaN;
  const endMs = ended ? Date.parse(ended.at) : NaN;
  const asked = last(of('approval.required'));
  const output = completed?.output;
  const files = typeof output === 'object' && output !== null && Array.isArray((output as { files?: unknown }).files)
    ? ((output as { files: unknown[] }).files.filter((f) => typeof f === 'string') as string[])
    : [];
  const steps = of('node.step');

  let decision: 'pending' | 'approved' | 'rejected' = 'approved';
  if (view.tool?.nodeId === node.id) decision = 'pending';
  else if (failed) decision = 'rejected';

  return {
    durationMs: Number.isNaN(startMs) || Number.isNaN(endMs) ? undefined : endMs - startMs,
    error: failed ? { code: failed.code, message: failed.message } : null,
    hasOutput: completed !== undefined,
    output,
    logs: of('node.log').map((e) => e.message ?? ''),
    steps: steps.map((e) => e.iter).filter((i): i is number => typeof i === 'number'),
    max: last(steps)?.max,
    approval: asked ? { plugin: asked.plugin, tool: asked.tool, args: asked.args, decision } : null,
    files,
  };
}

// Outputs of the nodes wired into `nodeId`; null when nothing is connected into it.
export function inputsOf(view: RunView, edges: readonly { source: string; target: string }[], nodeId: string): Record<string, unknown> | null {
  const sources = edges.filter((e) => e.target === nodeId).map((e) => e.source);
  if (sources.length === 0) return null;
  const out: Record<string, unknown> = {};
  for (const id of sources) {
    const done = last(view.events.filter((e) => e.nodeId === id && e.type === 'node.completed'));
    if (done) out[id] = done.output;
  }
  return out;
}

// One card per iteration up to max: earlier ones are done, the last one follows the node status.
export function stepStates(inspection: Pick<Inspection, 'steps' | 'max'>, status: NodeStatus | undefined): StepState[] {
  const last = Math.max(0, ...inspection.steps);
  const total = Math.max(last, inspection.max ?? 0);
  return Array.from({ length: total }, (_, i): StepState => {
    const n = i + 1;
    if (n < last) return 'succeeded';
    if (n > last) return 'pending';
    if (status === 'failed') return 'failed';
    return status === 'succeeded' ? 'succeeded' : 'running';
  });
}
