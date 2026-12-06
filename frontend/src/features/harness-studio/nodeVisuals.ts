import type { NodeType, WorkflowNode } from './schemas';

export interface NodeVisual {
  initials: string;
  tone: string;
}

const BY_TYPE: Record<NodeType, NodeVisual> = {
  trigger: { initials: 'TR', tone: 'bg-indigo-400 text-slate-950' },
  agent: { initials: 'Ag', tone: 'bg-violet-400 text-slate-950' },
  tool: { initials: 'SH', tone: 'bg-emerald-400 text-slate-950' },
  plugin: { initials: 'PL', tone: 'bg-slate-400 text-slate-950' },
  router: { initials: '?', tone: 'bg-amber-400 text-slate-950' },
  merge: { initials: 'MG', tone: 'bg-slate-300 text-slate-950' },
  loop: { initials: 'LP', tone: 'bg-sky-400 text-slate-950' },
  human: { initials: 'OK', tone: 'bg-rose-400 text-slate-950' },
};

// Colour by provider, never a remote image.
const BY_PROVIDER: readonly [string, NodeVisual][] = [
  ['github', { initials: 'GH', tone: 'bg-white text-slate-950' }],
  ['aws', { initials: 'aws', tone: 'bg-orange-400 text-slate-950' }],
  ['azure', { initials: 'Az', tone: 'bg-sky-400 text-slate-950' }],
  ['bitbucket', { initials: 'Bb', tone: 'bg-blue-500 text-white' }],
];

export function providerVisual(pluginId: string): NodeVisual {
  const id = pluginId.toLowerCase();
  const hit = BY_PROVIDER.find(([key]) => id.includes(key));
  return hit ? hit[1] : { initials: pluginId.slice(0, 2).toUpperCase() || 'PL', tone: BY_TYPE.plugin.tone };
}

export const typeVisual = (type: NodeType): NodeVisual => BY_TYPE[type];

export function nodeVisual(node: WorkflowNode): NodeVisual {
  const pluginId = node.config.pluginId;
  return typeof pluginId === 'string' && pluginId ? providerVisual(pluginId) : BY_TYPE[node.type];
}
