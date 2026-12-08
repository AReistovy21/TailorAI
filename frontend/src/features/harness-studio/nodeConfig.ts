import type { WorkflowNode } from './schemas';

export const ROLE_PATTERN = /^[a-z0-9][a-z0-9._-]{0,99}$/;
export const SAFE_NODE_ID_PATTERN = /^[A-Za-z0-9._-]+$/;
export const DEFAULT_MAX_MINUTES = 10;
export const MAX_AGENT_MINUTES = 60;
export const MAX_LOOP_ITERATIONS = 100;
export const MAX_JSON_BYTES = 64 * 1024;
export const MAX_TITLE_CHARS = 200;

export type ArgsParseResult =
  | { ok: true; value: Record<string, unknown> }
  | { ok: false; reason: 'invalidJson' | 'notObject' | 'tooLarge' };

const encoder = new TextEncoder();

export function utf8Bytes(text: string): number {
  return encoder.encode(text).length;
}

export function parseArgsJson(raw: string): ArgsParseResult {
  const trimmed = raw.trim();
  const source = trimmed.length === 0 ? '{}' : trimmed;
  if (utf8Bytes(source) > MAX_JSON_BYTES) {
    return { ok: false, reason: 'tooLarge' };
  }
  let parsed: unknown;
  try {
    parsed = JSON.parse(source);
  } catch {
    return { ok: false, reason: 'invalidJson' };
  }
  if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) {
    return { ok: false, reason: 'notObject' };
  }
  return { ok: true, value: parsed as Record<string, unknown> };
}

export function isSafeNodeId(id: string): boolean {
  return SAFE_NODE_ID_PATTERN.test(id);
}

export function composedFilesFor(node: WorkflowNode): string[] {
  const files = ['AGENTS.md'];
  if (isSafeNodeId(node.id)) {
    files.push(`nodes/${node.id}.md`);
  }
  const role = typeof node.config.role === 'string' ? node.config.role.trim() : '';
  if (role && ROLE_PATTERN.test(role)) {
    files.push(`prompts/${role}.md`);
  }
  return files;
}

export function updateNodeConfig(node: WorkflowNode, patch: Record<string, unknown>): WorkflowNode {
  const nextConfig: Record<string, unknown> = { ...node.config };
  for (const [key, value] of Object.entries(patch)) {
    if (value === undefined) {
      delete nextConfig[key];
    } else {
      nextConfig[key] = value;
    }
  }
  return { ...node, config: nextConfig };
}
