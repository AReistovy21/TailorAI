export interface SlashCommand {
  id: string;
  insert: string;
  /** Cursor position inside `insert` after applying (defaults to the end). */
  cursor?: number;
}

export const SLASH_COMMANDS: SlashCommand[] = [
  { id: 'h1', insert: '# ' },
  { id: 'h2', insert: '## ' },
  { id: 'h3', insert: '### ' },
  { id: 'bullet', insert: '- ' },
  { id: 'numbered', insert: '1. ' },
  { id: 'todo', insert: '- [ ] ' },
  { id: 'table', insert: '| Col 1 | Col 2 | Col 3 |\n| --- | --- | --- |\n|  |  |  |\n|  |  |  |', cursor: 2 },
  { id: 'quote', insert: '> ' },
  { id: 'code', insert: '```\n\n```', cursor: 4 },
  { id: 'divider', insert: '---\n' },
  { id: 'math', insert: '$$\n\n$$', cursor: 3 },
  { id: 'inlineMath', insert: '$$', cursor: 1 },
  { id: 'mermaid', insert: '```mermaid\nflowchart TD\n  A[Start] --> B[End]\n```' },
  { id: 'link', insert: '[](url)', cursor: 1 },
];

/** The `/query` that ends the text before the cursor, only at line start or after a space. */
export function slashQueryBefore(textBefore: string): { offset: number; query: string } | null {
  const m = /(^|\s)\/(\w*)$/.exec(textBefore);
  if (!m) return null;
  return { offset: m.index + (m[1]?.length ?? 0), query: m[2] ?? '' };
}

export function filterSlash(query: string, labels: Record<string, string>): SlashCommand[] {
  const q = query.toLowerCase();
  const label = (c: SlashCommand) => (labels[c.id] ?? '').toLowerCase();
  const prefix = (c: SlashCommand) => c.id.startsWith(q) || label(c).startsWith(q);
  const hits = SLASH_COMMANDS.filter((c) => prefix(c) || label(c).includes(q));
  return [...hits.filter(prefix), ...hits.filter((c) => !prefix(c))]; // prefix matches first
}
