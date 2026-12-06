import { z } from 'zod';
import type { McpPluginCreate } from './schemas';

export const ID_RE = /^[a-z0-9][a-z0-9._-]*$/;
export const SECRET_RE = /^[A-Z][A-Z0-9_]*$/;
const HOST_RE = /^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*$/;
const RESERVED = new Set(['PATH', 'SYSTEMROOT', 'TEMP', 'TMP', 'HOME', 'LANG']);
const RESERVED_PREFIXES = ['LD_', 'DYLD_', 'PYTHON'];

export const CAPABILITIES = ['tool', 'object_store', 'git_host', 'queue', 'compute', 'secrets'] as const;

export const isSecretName = (v: string) =>
  v.length <= 100 && SECRET_RE.test(v) && !RESERVED.has(v) && !RESERVED_PREFIXES.some((p) => v.startsWith(p));
export const isHost = (v: string) => v.length <= 253 && HOST_RE.test(v);

export interface McpFormValues {
  id: string;
  name: string;
  version: string;
  command: { value: string }[];
  capabilities: string[];
  secrets: string[];
  hosts: string[];
  writes: boolean;
  destructive: boolean;
  tools: { id: string; title: string; category: string; writes: boolean; destructive: boolean }[];
}

export const EMPTY_FORM: McpFormValues = {
  id: '',
  name: '',
  version: '0.1.0',
  command: [{ value: '' }],
  capabilities: [],
  secrets: [],
  hosts: [],
  writes: false,
  destructive: false,
  tools: [],
};

export interface McpFormMessages {
  idInvalid: string;
  nameRequired: string;
  versionRequired: string;
  commandInvalid: string;
  toolInvalid: string;
  toolExceeds: string;
}

export function buildMcpSchema(m: McpFormMessages) {
  const command = z.array(z.object({ value: z.string().min(1).max(500) })).min(1).max(20);
  const tool = z.object({
    id: z.string().regex(ID_RE).max(100),
    title: z.string().trim().min(1).max(200),
    category: z.string().trim().min(1).max(100),
    writes: z.boolean(),
    destructive: z.boolean(),
  });
  return z
    .object({
      id: z.string().regex(ID_RE, m.idInvalid).max(100, m.idInvalid),
      name: z.string().trim().min(1, m.nameRequired).max(200, m.nameRequired),
      version: z.string().trim().min(1, m.versionRequired).max(50, m.versionRequired),
      command: z.array(z.object({ value: z.string() })),
      capabilities: z.array(z.string().refine((c) => (CAPABILITIES as readonly string[]).includes(c))),
      secrets: z.array(z.string().refine(isSecretName)),
      hosts: z.array(z.string().refine(isHost)),
      writes: z.boolean(),
      destructive: z.boolean(),
      tools: z.array(z.object({ id: z.string(), title: z.string(), category: z.string(), writes: z.boolean(), destructive: z.boolean() })),
    })
    .superRefine((v, ctx) => {
      // Field-array item errors are shown as one message under the whole list.
      if (!command.safeParse(v.command).success) {
        ctx.addIssue({ code: 'custom', path: ['command'], message: m.commandInvalid });
      }
      const ids = v.tools.map((t) => t.id);
      if (!z.array(tool).safeParse(v.tools).success || new Set(ids).size !== ids.length) {
        ctx.addIssue({ code: 'custom', path: ['tools'], message: m.toolInvalid });
      } else if (v.tools.some((t) => (t.writes && !v.writes) || (t.destructive && !v.destructive))) {
        ctx.addIssue({ code: 'custom', path: ['tools'], message: m.toolExceeds });
      }
    });
}

export function toPayload(v: McpFormValues): McpPluginCreate {
  return {
    manifest: {
      id: v.id,
      name: v.name.trim(),
      version: v.version.trim(),
      kind: 'mcp',
      capabilities: v.capabilities,
      requiredSecrets: v.secrets,
      permissions: { networkHosts: v.hosts, writes: v.writes, destructive: v.destructive },
      nodes: v.tools.map((t) => ({ ...t, title: t.title.trim(), category: t.category.trim() })),
    },
    command: v.command.map((c) => c.value),
  };
}
