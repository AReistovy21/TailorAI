import { ArrowLeft } from 'lucide-react';
import { useMemo, useState } from 'react';
import { SectionTabs, type SectionTabItem } from '@/components/ui/SectionTabs';
import { StatusPill, type StatusPillTone } from '@/components/ui/StatusPill';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { inputsOf, inspectNode, stepStates, type StepState } from '../inspect';
import type { RunView } from '../runEvents';
import type { NodeStatus, WorkflowNode } from '../schemas';
import { JsonBlock } from './JsonBlock';

type Tab = 'state' | 'io' | 'tools' | 'logs' | 'files';

export interface NodeInspectorProps {
  node: WorkflowNode;
  view: RunView;
  edges: readonly { source: string; target: string }[];
  onBack: () => void;
  onOpenFiles: () => void;
}

const TONE: Record<NodeStatus, StatusPillTone> = {
  pending: 'neutral',
  running: 'info',
  waiting_input: 'warning',
  succeeded: 'success',
  failed: 'danger',
  skipped: 'neutral',
  cancelled: 'warning',
};
const CARD: Record<StepState, string> = {
  succeeded: 'border-emerald-400/50',
  running: 'border-accent',
  failed: 'border-rose-400',
  pending: 'border-white/10 text-muted',
};

function duration(ms: number): string {
  return ms < 1000 ? `${ms} ms` : `${+(ms / 1000).toFixed(1)} s`;
}

export function NodeInspector({ node, view, edges, onBack, onOpenFiles }: NodeInspectorProps) {
  const t = useT();
  const i = t.studio.inspector;
  const [tab, setTab] = useState<Tab>('state');
  const status = view.nodes[node.id]?.status;
  const info = useMemo(() => inspectNode(view, node), [view, node]);
  const input = useMemo(() => inputsOf(view, edges, node.id), [view, edges, node.id]);
  const tabs: readonly SectionTabItem<Tab>[] = [
    { id: 'state', label: i.tabState },
    { id: 'io', label: i.tabIo },
    { id: 'tools', label: i.tabTools },
    { id: 'logs', label: i.tabLogs },
    { id: 'files', label: i.tabFiles },
  ];

  const pluginId = typeof node.config.pluginId === 'string' ? node.config.pluginId : null;
  const tool = typeof node.config.tool === 'string' ? node.config.tool : null;
  const iter = view.nodes[node.id]?.iter;
  const max = view.nodes[node.id]?.max ?? info.max;
  const subtitle = [
    t.studio.workspace.nodes[node.type].title,
    pluginId ? `${pluginId}${tool ? `/${tool}` : ''}` : null,
    iter !== undefined ? `${i.iterationLabel} ${iter}${max ? ` ${i.of} ${max}` : ''}` : null,
  ]
    .filter(Boolean)
    .join(' · ');
  const decisions = { pending: i.decisionPending, approved: i.decisionApproved, rejected: i.decisionRejected };
  const empty = (text: string) => <p className="text-xs text-faint">{text}</p>;

  return (
    <aside aria-label={i.title} className="quant-glass-panel flex min-h-0 flex-col gap-3 rounded-[28px] p-4">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <h2 className="truncate text-sm font-semibold text-ink">{node.title || t.studio.workspace.nodes[node.type].title}</h2>
          <p className="truncate text-xs text-muted">{subtitle}</p>
        </div>
        <button
          type="button"
          onClick={onBack}
          aria-label={i.back}
          title={i.back}
          className="shrink-0 rounded-control border border-white/15 bg-white/5 p-1.5 text-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
      <SectionTabs idPrefix="inspector" ariaLabel={i.tabsLabel} tabs={tabs} activeTab={tab} onSelectTab={setTab} tabClassName="whitespace-nowrap px-2.5 py-2 text-xs">
        <div className="min-h-0 space-y-4 overflow-y-auto pt-3">
          {tab === 'state' ? (
            <>
              {status ? <StatusPill tone={TONE[status]} label={t.studio.workspace.nodeStatus[status]} /> : empty(i.noEvents)}
              {info.durationMs !== undefined ? (
                <p className="text-xs text-ink">
                  {i.duration}: {duration(info.durationMs)}
                </p>
              ) : null}
              {info.error ? (
                <p role="alert" className="text-xs text-danger">
                  {i.error}: {[info.error.code, info.error.message].filter(Boolean).join(' · ')}
                </p>
              ) : null}
              {info.steps.length > 0 ? (
                <section aria-label={i.loopTimeline}>
                  <h3 className="text-[11px] font-semibold uppercase tracking-wider text-accent">{i.loopTimeline}</h3>
                  <ol className="mt-2 grid grid-cols-3 gap-2">
                    {stepStates(info, status).map((state, n) => (
                      <li key={n} className={cn('quant-glass-inset border px-3 py-2 text-xs text-ink', CARD[state])}>
                        {i.iteration} {n + 1} · {{ succeeded: i.stepSucceeded, running: i.stepRunning, failed: i.stepFailed, pending: i.stepPending }[state]}
                      </li>
                    ))}
                  </ol>
                </section>
              ) : null}
            </>
          ) : null}
          {tab === 'io' ? (
            <div className="grid gap-3">
              <JsonBlock label={i.jsonIn} value={input ?? undefined} empty={i.noInput} />
              <JsonBlock label={i.jsonOut} value={info.hasOutput ? info.output : undefined} empty={i.noOutput} />
            </div>
          ) : null}
          {tab === 'tools' ? (
            <>
              {pluginId ? (
                <div className="quant-glass-inset space-y-1 p-3 text-xs">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-accent">{i.configured}</p>
                  <p className="font-mono text-ink">
                    {pluginId}
                    {tool ? ` / ${tool}` : ''}
                  </p>
                  {node.config.args !== undefined ? <pre className="whitespace-pre-wrap break-words font-mono text-[11px] text-muted">{JSON.stringify(node.config.args, null, 2)}</pre> : null}
                </div>
              ) : null}
              {info.approval ? (
                <div className="quant-glass-inset space-y-1 p-3 text-xs">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-amber-300">
                    {i.approval}: {decisions[info.approval.decision]}
                  </p>
                  <p className="font-mono text-ink">
                    {info.approval.plugin} / {info.approval.tool}
                  </p>
                  <pre className="whitespace-pre-wrap break-words font-mono text-[11px] text-muted">{JSON.stringify(info.approval.args, null, 2)}</pre>
                </div>
              ) : null}
              {!pluginId && !info.approval ? empty(i.toolsEmpty) : null}
            </>
          ) : null}
          {tab === 'logs' ? (
            info.logs.length === 0 ? (
              empty(i.logsEmpty)
            ) : (
              <ul className="space-y-2 text-xs">
                {info.logs.map((line, n) => (
                  <li key={n} className="quant-glass-inset break-words px-3 py-2 text-ink">
                    {line}
                  </li>
                ))}
              </ul>
            )
          ) : null}
          {tab === 'files' ? (
            <>
              {info.files.length === 0 ? empty(i.filesEmpty) : null}
              <ul className="space-y-1.5 font-mono text-xs text-ink">
                {info.files.map((f) => (
                  <li key={f}>{f}</li>
                ))}
              </ul>
              <button type="button" onClick={onOpenFiles} className="text-xs text-accent underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
                {i.openFiles}
              </button>
            </>
          ) : null}
        </div>
      </SectionTabs>
    </aside>
  );
}
