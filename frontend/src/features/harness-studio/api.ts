import { apiRequest } from '@/lib/http';
import {
  fileListSchema,
  type FileList,
  pluginListSchema,
  type Plugin,
  projectListSchema,
  projectSchema,
  type Project,
  type ProjectCreate,
  runListSchema,
  runSchema,
  type Run,
  workflowListSchema,
  workflowSchema,
  type Workflow,
  type WorkflowGraph,
} from './schemas';

const BASE = '/api/lab/harness';
const GET: RequestInit = { method: 'GET', headers: { Accept: 'application/json' } };

function send(method: string, body?: unknown): RequestInit {
  return {
    method,
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  };
}

export async function listProjects(): Promise<Project[]> {
  return (await apiRequest(`${BASE}/projects?limit=200`, projectListSchema, GET)).items;
}

export function getProject(projectId: string): Promise<Project> {
  return apiRequest(`${BASE}/projects/${projectId}`, projectSchema, GET);
}

export function createProject(payload: ProjectCreate): Promise<Project> {
  return apiRequest(`${BASE}/projects`, projectSchema, send('POST', payload));
}

export async function listPlugins(): Promise<Plugin[]> {
  return (await apiRequest(`${BASE}/plugins`, pluginListSchema, GET)).items;
}

export async function listWorkflows(projectId: string): Promise<Workflow[]> {
  return (await apiRequest(`${BASE}/projects/${projectId}/workflows`, workflowListSchema, GET)).items;
}

export function createWorkflow(projectId: string, name: string, graph: WorkflowGraph): Promise<Workflow> {
  return apiRequest(`${BASE}/projects/${projectId}/workflows`, workflowSchema, send('POST', { name, graph }));
}

export function updateWorkflow(projectId: string, workflow: Workflow, graph: WorkflowGraph): Promise<Workflow> {
  return apiRequest(
    `${BASE}/projects/${projectId}/workflows/${workflow.id}`,
    workflowSchema,
    send('PUT', { name: workflow.name, graph }),
  );
}

export function startRun(projectId: string, workflowId: string): Promise<Run> {
  return apiRequest(`${BASE}/projects/${projectId}/workflows/${workflowId}/runs`, runSchema, send('POST', { input: {} }));
}

export async function listRuns(projectId: string, workflowId: string): Promise<Run[]> {
  const query = new URLSearchParams({ workflowId, limit: '10' });
  return (await apiRequest(`${BASE}/projects/${projectId}/workflow-runs?${query.toString()}`, runListSchema, GET)).items;
}

export function resumeRun(projectId: string, runId: string, nodeId: string, data: Record<string, unknown>): Promise<Run> {
  return apiRequest(`${BASE}/projects/${projectId}/workflow-runs/${runId}/resume`, runSchema, send('POST', { nodeId, data }));
}

export function cancelRun(projectId: string, runId: string): Promise<Run> {
  return apiRequest(`${BASE}/projects/${projectId}/workflow-runs/${runId}/cancel`, runSchema, send('POST'));
}

export function listWorkFiles(projectId: string): Promise<FileList> {
  return apiRequest(`${BASE}/projects/${projectId}/files?area=work`, fileListSchema, GET);
}

export function runStreamUrl(projectId: string, runId: string): string {
  return `${BASE}/projects/${projectId}/workflow-runs/${runId}/stream`;
}

