import { ReactFlowProvider } from '@xyflow/react';
import { ArrowLeft, Trash2 } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { SectionTabs, type SectionTabItem } from '@/components/ui/SectionTabs';
import { StatusPill, type StatusPillTone } from '@/components/ui/StatusPill';
import { useT } from '@/lib/i18n';
import type { RunStatus } from '../schemas';
import { useWorkflowEditor } from '../hooks/useWorkflowEditor';
import { useWorkflowRun } from '../hooks/useWorkflowRun';
import { isSafeNodeId } from '../nodeConfig';
import { pendingApproval } from '../runEvents';
import { ControlFilesPanel } from './ControlFilesPanel';
import { LivePanel } from './LivePanel';
import { NodeInspector } from './NodeInspector';
import { NodePalette } from './NodePalette';
import { NodeSettingsPanel } from './NodeSettingsPanel';
import { ProjectSettingsPanel } from './ProjectSettingsPanel';
import { RunPanel } from './RunPanel';
import { WorkFilesPanel } from './WorkFilesPanel';
import { WorkflowCanvas } from './WorkflowCanvas';

type Tab = 'canvas' | 'live' | 'files' | 'settings';

const RUN_TONE: Record<RunStatus, StatusPillTone> = {
  queued: 'neutral',
  running: 'info',
  waiting_input: 'warning',
  succeeded: 'success',
  failed: 'danger',
  cancelled: 'warning',
};
const BUTTON =
  'inline-flex h-9 items-center gap-1.5 rounded-control px-4 text-xs font-semibold transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50';

export function StudioWorkspacePage() {
  const { projectId = '' } = useParams();
  const t = useT();
  const navigate = useNavigate();
  const editor = useWorkflowEditor(projectId);
  const run = useWorkflowRun(projectId, editor.workflow, editor.save, editor.dirty);
  const [tab, setTab] = useState<Tab>('canvas');
  const selectedId = editor.nodes.find((n) => n.selected)?.id ?? null;
  const [inspectedId, setInspectedId] = useState<string | null>(null);
  const [settingsId, setSettingsId] = useState<string | null>(null);
  const [invalidNodeIds, setInvalidNodeIds] = useState<Record<string, boolean>>({});
  const [requestedControlFile, setRequestedControlFile] = useState<{ path: string; seq: number } | null>(null);
  const handleNodeValidityChange = useCallback((nodeId: string, invalid: boolean) => {
    setInvalidNodeIds((prev) => {
      if (Boolean(prev[nodeId]) === invalid) return prev;
      if (!invalid) {
        const next = { ...prev };
        delete next[nodeId];
        return next;
      }
      return { ...prev, [nodeId]: true };
    });
  }, []);
  const hasInvalidNode = Object.keys(invalidNodeIds).length > 0;
  // Selecting a node opens the inspector and settings; "back" closes them until another node is selected.
  useEffect(() => {
    setInspectedId(selectedId);
    setSettingsId(selectedId);
  }, [selectedId]);
  const inspected = editor.nodes.find((n) => n.id === inspectedId)?.data.node ?? null;
  const settingsNode = editor.nodes.find((n) => n.id === settingsId)?.data.node ?? null;
  const otherNodeIds = useMemo(
    () => editor.nodes.filter((n) => n.id !== settingsId).map((n) => n.id),
    [editor.nodes, settingsId],
  );

  const tabs = useMemo<readonly SectionTabItem<Tab>[]>(
    () => [
      { id: 'canvas', label: t.studio.workspace.tabCanvas },
      { id: 'live', label: t.studio.workspace.tabLive },
      { id: 'files', label: t.studio.workspace.tabFiles },
      { id: 'settings', label: t.studio.workspace.tabSettings },
    ],
    [t.studio.workspace.tabCanvas, t.studio.workspace.tabLive, t.studio.workspace.tabFiles, t.studio.workspace.tabSettings],
  );
  const displayNodes = useMemo(
    () => editor.nodes.map((n) => ({ ...n, data: { ...n.data, ...run.view.nodes[n.id] } })),
    [editor.nodes, run.view.nodes],
  );
  const approval = pendingApproval(run.view, editor.nodes.map((n) => n.data.node));

  if (editor.status === 'loading') return <p className="text-sm text-muted">{t.studio.workspace.loading}</p>;
  if (editor.status !== 'ready' || !editor.project) {
    return (
      <p role="alert" className="text-sm text-danger">
        {editor.status === 'not_found' ? t.studio.workspace.notFound : t.studio.workspace.loadError}
      </p>
    );
  }

  const saveLabel = editor.saving ? t.studio.workspace.saving : t.studio.workspace.save;
  const anySelected = editor.nodes.some((n) => n.selected) || editor.edges.some((e) => e.selected);

  return (
    <section className="space-y-4">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-3">
          <Link
            to="/harness/studio"
            aria-label={t.studio.workspace.back}
            className="rounded-control border border-white/15 bg-white/5 p-1.5 text-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          </Link>
          <h1 className="truncate text-xl font-semibold tracking-tight text-ink">
            {t.studio.hub.heading} / {editor.project.name}
          </h1>
          {run.view.status ? <StatusPill tone={RUN_TONE[run.view.status]} label={t.studio.workspace.runStatus[run.view.status]} /> : null}
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-muted" aria-live="polite">
            {editor.dirty ? t.studio.workspace.unsaved : t.studio.workspace.saved}
          </span>
          <button type="button" disabled={!anySelected} onClick={editor.removeSelected} className={`${BUTTON} border border-white/20 bg-white/10 text-ink`}>
            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            {t.studio.workspace.removeSelected}
          </button>
          <button
            type="button"
            disabled={editor.saving || !editor.dirty || hasInvalidNode}
            title={hasInvalidNode ? t.studio.workspace.fixNodeErrors : undefined}
            onClick={() => void editor.save()}
            className={`${BUTTON} border border-white/20 bg-white/10 text-ink`}
          >
            {saveLabel}
          </button>
          {run.live ? (
            <button type="button" disabled={run.busy} onClick={() => void run.stop()} className={`${BUTTON} border border-rose-300/80 bg-red-700/85 text-white`}>
              {t.studio.workspace.stop}
            </button>
          ) : (
            <button type="button" disabled={run.busy || editor.saving} onClick={() => void run.start()} className={`${BUTTON} bg-accent text-page`}>
              {run.busy ? t.studio.workspace.starting : t.studio.workspace.run}
            </button>
          )}
        </div>
      </header>
      {hasInvalidNode ? (
        <p role="status" className="text-xs text-danger">
          {t.studio.workspace.fixNodeErrors}
        </p>
      ) : null}
      {editor.saveError ? (
        <p role="alert" className="text-xs text-danger">
          {editor.saveError}
        </p>
      ) : null}

      <SectionTabs idPrefix="studio" ariaLabel={t.studio.workspace.tabsLabel} tabs={tabs} activeTab={tab} onSelectTab={setTab}>
        <div className="pt-4">
          {tab === 'canvas' ? (
            <div className="grid gap-4 lg:grid-cols-[260px_minmax(0,1fr)_320px]">
              {settingsNode ? (
                <NodeSettingsPanel
                  node={settingsNode}
                  otherNodeIds={otherNodeIds}
                  onChange={editor.updateNode}
                  onValidityChange={handleNodeValidityChange}
                  onOpenNodeFile={(nodeId) => {
                    if (!isSafeNodeId(nodeId)) return;
                    setRequestedControlFile((prev) => ({ path: `nodes/${nodeId}.md`, seq: (prev?.seq ?? 0) + 1 }));
                    setTab('files');
                  }}
                  onBack={() => setSettingsId(null)}
                />
              ) : (
                <NodePalette plugins={editor.plugins.filter((p) => editor.project?.plugins.some((r) => r.pluginId === p.pluginId && r.enabled))} onAdd={editor.add} />
              )}
              <ReactFlowProvider>
                <WorkflowCanvas
                  nodes={displayNodes}
                  edges={editor.edges}
                  onNodesChange={editor.onNodesChange}
                  onEdgesChange={editor.onEdgesChange}
                  onConnect={editor.onConnect}
                />
              </ReactFlowProvider>
              {inspected ? (
                <NodeInspector node={inspected} view={run.view} edges={editor.edges} onBack={() => setInspectedId(null)} onOpenFiles={() => setTab('files')} />
              ) : (
                <RunPanel view={run.view} approval={approval} busy={run.busy} error={run.error} onAnswer={(id, ok) => void run.answer(id, ok)} />
              )}
            </div>
          ) : tab === 'live' ? (
            <LivePanel projectId={projectId} runId={run.runId} view={run.view} live={run.live} />
          ) : tab === 'files' ? (
            <div className="space-y-4">
              <ControlFilesPanel projectId={projectId} requestedFile={requestedControlFile} />
              <WorkFilesPanel projectId={projectId} />
            </div>
          ) : (
            <ProjectSettingsPanel projectId={projectId} onProjectChanged={editor.setProject} onDeleted={() => navigate('/harness/studio')} />
          )}
        </div>
      </SectionTabs>
    </section>
  );
}
