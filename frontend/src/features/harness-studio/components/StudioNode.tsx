import { Handle, type NodeProps, Position } from '@xyflow/react';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { BRANCH_HANDLES, type StudioFlowNode } from '../graph';
import { nodeVisual } from '../nodeVisuals';

const RING: Record<string, string> = {
  running: 'border-accent shadow-[0_0_0_1px_var(--color-accent)]',
  waiting_input: 'border-amber-400',
  succeeded: 'border-emerald-400/70',
  failed: 'border-rose-400',
  cancelled: 'border-amber-400/60',
};
const DOT: Record<string, string> = {
  running: 'bg-accent motion-safe:animate-pulse',
  waiting_input: 'bg-amber-400',
  succeeded: 'bg-emerald-400',
  failed: 'bg-rose-400',
  cancelled: 'bg-amber-400',
  skipped: 'bg-faint',
  pending: 'bg-faint',
};
const HANDLE = '!h-2.5 !w-2.5 !border-2 !border-page !bg-accent';

export function StudioNode({ data, selected }: NodeProps<StudioFlowNode>) {
  const t = useT();
  const { node, status, iter, max } = data;
  const copy = t.studio.workspace.nodes[node.type];
  const title = node.title || copy.title;
  const visual = nodeVisual(node);
  const branches = BRANCH_HANDLES[node.type];
  const configured = typeof node.config.pluginId === 'string' ? `${node.config.pluginId}` : copy.subtitle;
  const loopMax = max ?? (typeof node.config.maxIterations === 'number' ? node.config.maxIterations : undefined);

  return (
    <div
      className={cn(
        'quant-glass-inset relative flex min-w-[190px] items-center gap-3 px-3.5 py-3',
        selected && 'ring-2 ring-accent',
        status && RING[status],
      )}
    >
      {node.type === 'trigger' ? null : <Handle type="target" position={Position.Left} className={HANDLE} />}
      <span aria-hidden="true" className={cn('flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-xs font-bold', visual.tone)}>
        {visual.initials}
      </span>
      <span className="min-w-0">
        <span className="block truncate text-xs font-semibold text-ink">{title}</span>
        <span className="block truncate text-[11px] text-muted">
          {node.type === 'loop' && iter !== undefined ? `${t.studio.workspace.iterationPrefix} ${iter}/${loopMax ?? '?'}` : configured}
        </span>
      </span>
      {status ? (
        <span
          role="img"
          aria-label={`${title}: ${t.studio.workspace.nodeStatus[status]}`}
          className={cn('absolute right-2 top-2 h-2 w-2 rounded-full', DOT[status])}
        />
      ) : null}
      {branches ? (
        branches.map((id, i) => (
          <span key={id}>
            <Handle id={id} type="source" position={Position.Right} style={{ top: `${30 + i * 40}%` }} className={HANDLE} />
            <span
              aria-hidden="true"
              style={{ top: `${30 + i * 40}%` }}
              className="pointer-events-none absolute right-3 -translate-y-1/2 text-[10px] text-faint"
            >
              {id}
            </span>
          </span>
        ))
      ) : (
        <Handle type="source" position={Position.Right} className={HANDLE} />
      )}
    </div>
  );
}
