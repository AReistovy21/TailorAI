import { addEdge, type Connection, type Edge, type EdgeChangeset, type NodeChangeset } from '@xyflow/react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ApiError } from '@/lib/http';
import { useT } from '@/lib/i18n';
import { createWorkflow, getProject, listPlugins, listWorkflows, updateWorkflow } from '../api';
import { addNode, defaultGraph, fromFlow, type PluginNodeOptions, type StudioFlowNode, toFlow } from '../graph';
import type { NodeType, Plugin, Project, Workflow, WorkflowNode } from '../schemas';

export type EditorStatus = 'loading' | 'ready' | 'error' | 'not_found';

const WORKFLOW_NAME = 'Workflow';
// Selection and measuring are not edits.
const NON_EDIT = new Set(['select', 'dimensions']);

export function useWorkflowEditor(projectId: string) {
  const navigate = useNavigate();
  const t = useT();
  const [status, setStatus] = useState<EditorStatus>('loading');
  const [project, setProject] = useState<Project | null>(null);
  const [plugins, setPlugins] = useState<Plugin[]>([]);
  const [workflow, setWorkflow] = useState<Workflow | null>(null);
  const [nodes, setNodes] = useState<StudioFlowNode[]>([]);
  const [edges, setEdges] = useState<Edge[]>([]);
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  // One create per project even if the effect runs twice (StrictMode).
  const initialCreate = useRef<{ projectId: string; promise: Promise<Workflow> } | null>(null);

  useEffect(() => {
    let cancelled = false;
    setStatus('loading');
    Promise.all([getProject(projectId), listPlugins(), listWorkflows(projectId)])
      .then(async ([loadedProject, loadedPlugins, workflows]) => {
        let first = workflows[0] ?? null;
        let createFailed = false;
        if (!first) {
          if (initialCreate.current?.projectId !== projectId) {
            initialCreate.current = { projectId, promise: createWorkflow(projectId, WORKFLOW_NAME, defaultGraph()) };
          }
          try {
            first = await initialCreate.current.promise;
          } catch {
            initialCreate.current = null;
            createFailed = true;
          }
        }
        if (cancelled) return;
        const flow = toFlow(first ? first.graph : defaultGraph());
        setProject(loadedProject);
        setPlugins(loadedPlugins);
        setWorkflow(first);
        setNodes(flow.nodes);
        setEdges(flow.edges);
        setDirty(createFailed);
        setSaveError(createFailed ? t.studio.workspace.saveError : null);
        setStatus('ready');
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true });
          return;
        }
        setStatus(error instanceof ApiError && error.status === 404 ? 'not_found' : 'error');
      });
    return () => {
      cancelled = true;
    };
  }, [projectId, navigate, t.studio.workspace.saveError]);

  const onNodesChange = useCallback((changes: NodeChangeset<StudioFlowNode>) => {
    setNodes((current) => changes.applyTo(current));
    if (changes.toArray().some((c) => !NON_EDIT.has(c.type))) setDirty(true);
  }, []);

  const onEdgesChange = useCallback((changes: EdgeChangeset) => {
    setEdges((current) => changes.applyTo(current));
    if (changes.toArray().some((c) => !NON_EDIT.has(c.type))) setDirty(true);
  }, []);

  const onConnect = useCallback((connection: Connection) => {
    setEdges((current) => addEdge(connection, current));
    setDirty(true);
  }, []);

  const add = useCallback(
    (type: NodeType, plugin?: PluginNodeOptions) => {
      setNodes((current) => toFlow(addNode(fromFlow(current, []), type, plugin)).nodes);
      setDirty(true);
    },
    [],
  );

  const removeSelected = useCallback(() => {
    const gone = new Set(nodes.filter((n) => n.selected).map((n) => n.id));
    setNodes((current) => current.filter((n) => !gone.has(n.id)));
    setEdges((current) => current.filter((e) => !(e.selected || gone.has(e.source) || gone.has(e.target))));
    setDirty(true);
  }, [nodes]);

  const updateNode = useCallback((updated: WorkflowNode) => {
    setNodes((current) =>
      current.map((n) => (n.id === updated.id ? { ...n, data: { ...n.data, node: updated } } : n)),
    );
    setDirty(true);
  }, []);

  const save = useCallback(async (): Promise<Workflow | null> => {
    setSaving(true);
    setSaveError(null);
    try {
      const graph = fromFlow(nodes, edges);
      const saved = workflow
        ? await updateWorkflow(projectId, workflow, graph)
        : await createWorkflow(projectId, WORKFLOW_NAME, graph);
      setWorkflow(saved);
      setDirty(false);
      return saved;
    } catch {
      setSaveError(t.studio.workspace.saveError);
      return null;
    } finally {
      setSaving(false);
    }
  }, [nodes, edges, workflow, projectId, t.studio.workspace.saveError]);

  return { status, project, setProject, plugins, workflow, nodes, edges, dirty, saving, saveError, onNodesChange, onEdgesChange, onConnect, add, removeSelected, updateNode, save };
}
