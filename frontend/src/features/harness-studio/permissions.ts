export const MODES = ['allow', 'ask', 'deny'] as const;
export type Mode = (typeof MODES)[number];
export type ToolKind = 'read' | 'write' | 'destructive';
export type Tools = Record<string, Mode>;

export interface ToolNode {
  id: string;
  writes?: unknown;
  destructive?: unknown;
}

export function toolKind(node: ToolNode): ToolKind {
  if (node.destructive === true) return 'destructive';
  return node.writes === true ? 'write' : 'read';
}

export function defaultMode(kind: ToolKind): Mode {
  return kind === 'read' ? 'allow' : 'ask';
}

/** Every tool with its explicit mode, or its default. */
export function effectiveModes(nodes: ToolNode[], tools: Tools): Tools {
  return Object.fromEntries(nodes.map((n) => [n.id, tools[n.id] ?? defaultMode(toolKind(n))]));
}

/** Only the modes that differ from the default, so defaults can change later. */
export function diffFromDefaults(nodes: ToolNode[], modes: Tools): Tools {
  return Object.fromEntries(nodes.filter((n) => modes[n.id] !== defaultMode(toolKind(n))).map((n) => [n.id, modes[n.id] as Mode]));
}

export type Preset = 'readWrite' | 'readOnly';

export function presetModes(nodes: ToolNode[], preset: Preset): Tools {
  return Object.fromEntries(nodes.map((n) => [n.id, preset === 'readOnly' && toolKind(n) !== 'read' ? 'deny' : defaultMode(toolKind(n))]));
}

export function activePreset(nodes: ToolNode[], modes: Tools): Preset | 'custom' {
  const same = (preset: Preset) => nodes.every((n) => presetModes(nodes, preset)[n.id] === modes[n.id]);
  if (same('readWrite')) return 'readWrite';
  return same('readOnly') ? 'readOnly' : 'custom';
}
