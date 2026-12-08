import { apiRequest, apiRequestVoid } from '@/lib/http';
import {
  type ControlFile,
  controlFileSchema,
  type ControlScan,
  controlScanSchema,
  fileContentSchema,
  type FileContent,
  fileListSchema,
  type HooksDoc,
  hooksDocSchema,
  type ProjectUpdate,
  type FileList,
  pluginListSchema,
  presetListSchema,
  type McpPluginCreate,
  type Preset,
  type Plugin,
  pluginSchema,
  projectListSchema,
  projectSchema,
  type Project,
  type ProjectCreate,
  type RemoteEngine,
  type RemoteMcp,
  remoteMcpListSchema,
  remoteMcpSchema,
  type ToolPolicy,
  toolPolicyListSchema,
  remoteEngineSchema,
  type RemoteEngineSave,
  runChangesSchema,
  type RunChanges,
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
  return (await apiRequest(`${BASE}/projects?limit=100`, projectListSchema, GET)).items;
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

export async function listPluginPresets(): Promise<Preset[]> {
  return (await apiRequest(`${BASE}/plugins/presets`, presetListSchema, GET)).items;
}

export function installPluginPreset(presetId: string): Promise<Plugin> {
  return apiRequest(`${BASE}/plugins/preset`, pluginSchema, send('POST', { presetId }));
}

export function registerMcpPlugin(payload: McpPluginCreate): Promise<Plugin> {
  return apiRequest(`${BASE}/plugins/mcp`, pluginSchema, send('POST', payload));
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

export function getWorkFile(projectId: string, path: string): Promise<FileContent> {
  return apiRequest(`${BASE}/projects/${projectId}/files/content?area=work&${new URLSearchParams({ path }).toString()}`, fileContentSchema, GET);
}

export function getRunChanges(projectId: string, runId: string): Promise<RunChanges> {
  return apiRequest(`${BASE}/projects/${projectId}/workflow-runs/${runId}/changes`, runChangesSchema, GET);
}

export function runStreamUrl(projectId: string, runId: string): string {
  return `${BASE}/projects/${projectId}/workflow-runs/${runId}/stream`;
}


const projectPath = (projectId: string) => `${BASE}/projects/${projectId}`;
const pathQuery = (path: string) => new URLSearchParams({ path }).toString();

export function updateProject(projectId: string, patch: ProjectUpdate): Promise<Project> {
  return apiRequest(projectPath(projectId), projectSchema, send('PATCH', patch));
}

export function deleteProject(projectId: string): Promise<void> {
  return apiRequestVoid(projectPath(projectId), send('DELETE'));
}

export function getControl(projectId: string): Promise<ControlScan> {
  return apiRequest(`${projectPath(projectId)}/control`, controlScanSchema, GET);
}

export function getControlFile(projectId: string, path: string): Promise<FileContent> {
  return apiRequest(`${projectPath(projectId)}/files/content?area=control&${pathQuery(path)}`, fileContentSchema, GET);
}

export function putControlFile(projectId: string, path: string, content: string): Promise<ControlFile> {
  return apiRequest(`${projectPath(projectId)}/control/files/content?${pathQuery(path)}`, controlFileSchema, send('PUT', { content }));
}

export function deleteControlFile(projectId: string, path: string): Promise<void> {
  return apiRequestVoid(`${projectPath(projectId)}/control/files/content?${pathQuery(path)}`, send('DELETE'));
}

export function getHooks(projectId: string): Promise<HooksDoc> {
  return apiRequest(`${projectPath(projectId)}/control/hooks`, hooksDocSchema, GET);
}

export function putHooks(projectId: string, doc: HooksDoc): Promise<HooksDoc> {
  return apiRequest(`${projectPath(projectId)}/control/hooks`, hooksDocSchema, send('PUT', doc));
}

export function writeSecret(pluginId: string, name: string, value: string): Promise<void> {
  return apiRequestVoid(`${BASE}/plugins/${encodeURIComponent(pluginId)}/secrets/${encodeURIComponent(name)}`, send('PUT', { value }));
}

export function deleteSecret(pluginId: string, name: string): Promise<void> {
  return apiRequestVoid(`${BASE}/plugins/${encodeURIComponent(pluginId)}/secrets/${encodeURIComponent(name)}`, send('DELETE'));
}

export function getRemoteEngine(): Promise<RemoteEngine> {
  return apiRequest(`${BASE}/remote-engine`, remoteEngineSchema, GET);
}

export function saveRemoteEngine(payload: RemoteEngineSave): Promise<RemoteEngine> {
  return apiRequest(`${BASE}/remote-engine`, remoteEngineSchema, send('PUT', payload));
}

export function deleteRemoteEngine(): Promise<void> {
  return apiRequestVoid(`${BASE}/remote-engine`, send('DELETE'));
}

export interface RemoteMcpCreate {
  pluginId: string;
  name: string;
  url: string;
  authHeader: string;
  token?: string;
}

export async function listRemoteMcp(): Promise<RemoteMcp[]> {
  return (await apiRequest(`${BASE}/plugins/remote-mcp`, remoteMcpListSchema, GET)).items;
}

export function addRemoteMcp(payload: RemoteMcpCreate): Promise<RemoteMcp> {
  return apiRequest(`${BASE}/plugins/remote-mcp`, remoteMcpSchema, send('POST', payload));
}

export function refreshRemoteMcp(pluginId: string): Promise<RemoteMcp> {
  return apiRequest(`${BASE}/plugins/remote-mcp/${encodeURIComponent(pluginId)}/refresh`, remoteMcpSchema, send('POST'));
}

export function deleteRemoteMcp(pluginId: string): Promise<void> {
  return apiRequestVoid(`${BASE}/plugins/remote-mcp/${encodeURIComponent(pluginId)}`, send('DELETE'));
}

export async function listToolPolicies(pluginId: string): Promise<ToolPolicy[]> {
  return (await apiRequest(`${BASE}/plugins/${encodeURIComponent(pluginId)}/tools`, toolPolicyListSchema, GET)).items;
}

export async function saveToolPolicies(pluginId: string, items: { name: string; decision: ToolPolicy['decision'] }[]): Promise<ToolPolicy[]> {
  return (await apiRequest(`${BASE}/plugins/${encodeURIComponent(pluginId)}/tools`, toolPolicyListSchema, send('PUT', { items }))).items;
}
