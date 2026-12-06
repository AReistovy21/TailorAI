import { z } from 'zod';

// The id is derived from the name: the form has no id field (design 14).
export function slugify(name: string): string {
  return name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 100);
}

const HEADER_RE = /^[A-Za-z][A-Za-z0-9-]*$/;

export interface RemoteFormMessages {
  nameRequired: string;
  urlHttps: string;
  headerInvalid: string;
}

export function buildRemoteSchema(m: RemoteFormMessages) {
  return z.object({
    name: z.string().trim().min(1, m.nameRequired).max(200),
    url: z.string().trim().min(1, m.urlHttps).max(2048).refine((v) => v.startsWith('https://'), m.urlHttps),
    authHeader: z.string().trim().regex(HEADER_RE, m.headerInvalid).max(100),
    token: z.string().max(8192),
  });
}
export type RemoteFormValues = z.infer<ReturnType<typeof buildRemoteSchema>>;

export const REMOTE_ERROR_CODES = [
  'url_not_allowed',
  'remote_mcp_auth_rejected',
  'remote_mcp_unavailable',
  'too_many_attempts',
  'remote_mcp_limit',
  'plugin_exists',
  'plugin_in_use',
  'secret_missing',
  'tool_not_found',
] as const;
