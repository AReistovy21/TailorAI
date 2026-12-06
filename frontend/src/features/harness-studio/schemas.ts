import { z } from 'zod';

export const toolModeSchema = z.enum(['allow', 'ask', 'deny']);
export const pluginRefSchema = z.object({ pluginId: z.string(), enabled: z.boolean(), tools: z.record(toolModeSchema).default({}) });

export const SOURCE_KINDS = ['local', 'github', 'bitbucket', 'other'] as const;
export type SourceKind = (typeof SOURCE_KINDS)[number];
export const projectSourceSchema = z.object({
  kind: z.enum(SOURCE_KINDS),
  repository: z.string().max(300).nullable().optional(),
  branch: z.string().max(100).nullable().optional(),
});
export type ProjectSource = z.infer<typeof projectSourceSchema>;

export const projectSchema = z.object({
  id: z.string().uuid(),
  name: z.string(),
  inferenceProfileId: z.string().uuid().nullable(),
  plugins: z.array(pluginRefSchema),
  modelDownloadId: z.string().uuid().nullable(),
  source: projectSourceSchema.nullable(),
  status: z.enum(['idle', 'running']),
  createdAt: z.string(),
  updatedAt: z.string(),
});
export const projectListSchema = z.object({ items: z.array(projectSchema), total: z.number().int() });
export type Project = z.infer<typeof projectSchema>;

export const projectCreateSchema = z.object({
  name: z.string().trim().min(1).max(100),
  inferenceProfileId: z.string().uuid().nullable().optional(),
  modelDownloadId: z.string().uuid().nullable().optional(),
  source: projectSourceSchema.nullable().optional(),
  plugins: z.array(pluginRefSchema).max(50),
});
export type ProjectCreate = z.infer<typeof projectCreateSchema>;

export const pluginNodeSchema = z.object({ id: z.string(), title: z.string(), category: z.string() }).passthrough();
export const pluginSchema = z.object({
  pluginId: z.string(),
  name: z.string(),
  kind: z.enum(['mcp', 'native']),
  capabilities: z.array(z.string()),
  nodes: z.array(pluginNodeSchema),
  requiredSecrets: z.array(z.string()),
  secretsSet: z.array(z.string()),
});
export const pluginListSchema = z.object({ items: z.array(pluginSchema), total: z.number().int() });
export type Plugin = z.infer<typeof pluginSchema>;

export const PRESET_GROUPS = ['code_host', 'cloud', 'data', 'tools'] as const;
export const presetSchema = z.object({
  presetId: z.string(),
  group: z.enum(PRESET_GROUPS),
  name: z.string(),
  description: z.string(),
  capabilities: z.array(z.string()),
  requiredSecrets: z.array(z.string()),
  networkHosts: z.array(z.string()),
  tools: z.array(z.object({ id: z.string(), title: z.string(), writes: z.boolean(), destructive: z.boolean() })),
  installed: z.boolean(),
});
export const presetListSchema = z.object({ items: z.array(presetSchema), total: z.number().int() });
export type Preset = z.infer<typeof presetSchema>;

export interface McpPluginCreate {
  manifest: {
    id: string;
    name: string;
    version: string;
    kind: 'mcp';
    capabilities: string[];
    requiredSecrets: string[];
    permissions: { networkHosts: string[]; writes: boolean; destructive: boolean };
    nodes: { id: string; title: string; category: string; writes: boolean; destructive: boolean }[];
  };
  command: string[];
}

export const NODE_TYPES = ['trigger', 'agent', 'tool', 'plugin', 'router', 'merge', 'loop', 'human'] as const;
export type NodeType = (typeof NODE_TYPES)[number];

export const workflowNodeSchema = z.object({
  id: z.string(),
  type: z.enum(NODE_TYPES),
  title: z.string(),
  config: z.record(z.unknown()),
  files: z.array(z.object({ area: z.literal('control'), path: z.string() })),
  onError: z.enum(['fail', 'continue']),
});
export const workflowGraphSchema = z.object({
  nodes: z.array(workflowNodeSchema),
  edges: z.array(z.object({ source: z.string(), target: z.string(), label: z.string().nullable().optional() })),
});
export type WorkflowNode = z.infer<typeof workflowNodeSchema>;
export type WorkflowGraph = z.infer<typeof workflowGraphSchema>;

export const workflowSchema = z.object({
  id: z.string().uuid(),
  projectId: z.string().uuid(),
  name: z.string(),
  graph: workflowGraphSchema,
  createdAt: z.string(),
  updatedAt: z.string(),
});
export const workflowListSchema = z.object({ items: z.array(workflowSchema), total: z.number().int() });
export type Workflow = z.infer<typeof workflowSchema>;

export const RUN_STATUSES = ['queued', 'running', 'waiting_input', 'succeeded', 'failed', 'cancelled'] as const;
export type RunStatus = (typeof RUN_STATUSES)[number];
export const NODE_STATUSES = ['pending', 'running', 'waiting_input', 'succeeded', 'failed', 'skipped', 'cancelled'] as const;
export type NodeStatus = (typeof NODE_STATUSES)[number];

export const nodeStateSchema = z.object({
  nodeId: z.string(),
  status: z.enum(NODE_STATUSES),
  iter: z.number().int().nullable().optional(),
});
export const runSchema = z.object({
  id: z.string().uuid(),
  workflowId: z.string().uuid(),
  projectId: z.string().uuid(),
  status: z.enum(RUN_STATUSES),
  error: z.string().nullable().optional(),
  nodeStates: z.array(nodeStateSchema),
  startedAt: z.string(),
  finishedAt: z.string().nullable().optional(),
});
export const runListSchema = z.object({ items: z.array(runSchema), total: z.number().int() });
export type Run = z.infer<typeof runSchema>;

export const fileListSchema = z.object({
  area: z.enum(['work', 'control']),
  items: z.array(z.object({ path: z.string(), isDir: z.boolean(), size: z.number().int() })),
  truncated: z.boolean(),
});
export type FileList = z.infer<typeof fileListSchema>;

export const MAX_CONTROL_BYTES = 64 * 1024;
export const controlFileSchema = z.object({
  path: z.string(),
  kind: z.enum(['agents', 'skill', 'prompt', 'node']),
  size: z.number().int(),
  sha256: z.string(),
  valid: z.boolean(),
  error: z.string().nullable().optional(),
});
export type ControlFile = z.infer<typeof controlFileSchema>;
export const controlScanSchema = z.object({
  files: z.array(controlFileSchema),
  hooks: z.object({ valid: z.boolean(), count: z.number().int(), error: z.string().nullable().optional() }),
  hash: z.string(),
});
export type ControlScan = z.infer<typeof controlScanSchema>;
export const fileContentSchema = z.object({
  area: z.enum(['work', 'control']),
  path: z.string(),
  size: z.number().int(),
  content: z.string(),
  truncated: z.boolean(),
});
export type FileContent = z.infer<typeof fileContentSchema>;
export const runChangesSchema = z.object({
  items: z.array(z.object({ path: z.string(), status: z.enum(['added', 'modified', 'removed']), diff: z.string() })),
});
export type RunChanges = z.infer<typeof runChangesSchema>;
export const hooksDocSchema = z.object({
  hooks: z.array(z.object({ event: z.string(), type: z.string() }).passthrough()),
});
export type HooksDoc = z.infer<typeof hooksDocSchema>;
export type ProjectUpdate = Partial<Pick<Project, 'name' | 'inferenceProfileId' | 'modelDownloadId' | 'plugins'>>;

// One engine event of a run (SSE `data`); only the fields the UI reads.
export const runEventSchema = z
  .object({
    seq: z.number().int(),
    type: z.string(),
    at: z.string(),
    nodeId: z.string().optional(),
    message: z.string().optional(),
    code: z.string().optional(),
    iter: z.number().int().optional(),
    max: z.number().int().optional(),
    status: z.string().optional(),
    plugin: z.string().optional(),
    tool: z.string().optional(),
    args: z.unknown().optional(),
    output: z.unknown().optional(),
  })
  .passthrough();
export type RunEvent = z.infer<typeof runEventSchema>;

export const remoteEngineSchema = z.object({
  configured: z.boolean(),
  podId: z.string().nullable(),
  port: z.number().int().nullable(),
  model: z.string().nullable(),
  baseUrl: z.string().nullable(),
  hasApiKey: z.boolean(),
});
export type RemoteEngine = z.infer<typeof remoteEngineSchema>;
export interface RemoteEngineSave {
  podId: string;
  port: number;
  model: string;
  apiKey?: string;
}

export const remoteMcpSchema = z.object({
  pluginId: z.string(),
  name: z.string(),
  url: z.string(),
  host: z.string(),
  authHeader: z.string(),
  hasToken: z.boolean(),
  toolCount: z.number().int(),
});
export type RemoteMcp = z.infer<typeof remoteMcpSchema>;
export const remoteMcpListSchema = z.object({ items: z.array(remoteMcpSchema), total: z.number().int() });

export const toolPolicySchema = z.object({
  name: z.string(),
  description: z.string(),
  kind: z.enum(['read', 'write', 'destructive']),
  decision: z.enum(['allow', 'ask', 'deny']),
});
export type ToolPolicy = z.infer<typeof toolPolicySchema>;
export const toolPolicyListSchema = z.object({ items: z.array(toolPolicySchema), total: z.number().int() });
