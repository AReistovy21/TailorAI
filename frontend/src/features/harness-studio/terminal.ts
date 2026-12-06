import type { RunEvent } from './schemas';

export interface TerminalEntry {
  callId: string;
  nodeId?: string;
  command: string;
  output?: string;
  status: 'running' | 'completed' | 'failed';
}

function parsed(event: RunEvent): Record<string, unknown> | null {
  if (event.type !== 'node.log' || !event.message) return null;
  try {
    const value: unknown = JSON.parse(event.message);
    return typeof value === 'object' && value !== null ? (value as Record<string, unknown>) : null;
  } catch {
    return null; // truncated or plain-text log line
  }
}

// bash tool calls of the agent nodes, each paired with its result by callId.
export function terminalEntries(events: readonly RunEvent[]): TerminalEntry[] {
  const entries = new Map<string, TerminalEntry>();
  for (const event of events) {
    const data = parsed(event);
    if (!data || typeof data.callId !== 'string') continue;
    if (data.type === 'tool_call' && data.tool === 'bash') {
      const input = data.input as { command?: unknown } | undefined;
      const command = typeof input?.command === 'string' ? input.command : '';
      entries.set(data.callId, { callId: data.callId, nodeId: event.nodeId, command, status: 'running' });
    } else if (data.type === 'tool_result') {
      const entry = entries.get(data.callId);
      if (!entry) continue;
      entry.status = data.status === 'failed' ? 'failed' : 'completed';
      entry.output = typeof data.result === 'string' ? data.result : '';
    }
  }
  return [...entries.values()];
}
