// Pure scanners for the live preview (math, images); no DOM, so they are unit-tested.

export interface Span {
  from: number;
  to: number;
}

export function findInlineMath(line: string): (Span & { expr: string })[] {
  const out: (Span & { expr: string })[] = [];
  const re = /(?<!\$)\$(?![\s$])((?:[^$\\\n]|\\.)+?)(?<![\s\\])\$(?!\$)/g;
  for (let m = re.exec(line); m; m = re.exec(line)) out.push({ from: m.index, to: m.index + m[0].length, expr: m[1] ?? '' });
  return out;
}

export interface MathBlock {
  start: number;
  end: number;
  expr: string;
}

/** `$$ ... $$` blocks as line indices (inclusive); lines inside ``` fences are skipped. */
export function findMathBlocks(lines: string[]): MathBlock[] {
  const out: MathBlock[] = [];
  let fenced = false;
  for (let i = 0; i < lines.length; i += 1) {
    const t = (lines[i] ?? '').trim();
    if (t.startsWith('```')) fenced = !fenced;
    if (fenced || !t.startsWith('$$')) continue;
    if (t.length > 4 && t.endsWith('$$')) {
      out.push({ start: i, end: i, expr: t.slice(2, -2).trim() });
      continue;
    }
    if (t !== '$$') continue;
    const body: string[] = [];
    for (let j = i + 1; j < lines.length; j += 1) {
      const u = (lines[j] ?? '').trim();
      if (u.startsWith('```')) break;
      if (u === '$$') {
        out.push({ start: i, end: j, expr: body.join('\n').trim() });
        i = j;
        break;
      }
      body.push(lines[j] ?? '');
    }
  }
  return out;
}

/** Images whose address is on this site; remote or protocol-relative addresses are left as text. */
export function findImages(line: string): (Span & { alt: string; src: string })[] {
  const out: (Span & { alt: string; src: string })[] = [];
  const re = /!\[([^\]]*)\]\((\/(?!\/)[^)\s]*)\)/g;
  for (let m = re.exec(line); m; m = re.exec(line)) out.push({ from: m.index, to: m.index + m[0].length, alt: m[1] ?? '', src: m[2] ?? '' });
  return out;
}

/** Obsidian note links `[[note]]` or `[[note|text]]`; image embeds (`![[...]]`) are not links. Shown as plain text, not followed. */
export function findWikiLinks(line: string): (Span & { text: string })[] {
  const out: (Span & { text: string })[] = [];
  const re = /(?<!!)\[\[([^\]|]+)(?:\|([^\]]*))?\]\]/g;
  for (let m = re.exec(line); m; m = re.exec(line)) out.push({ from: m.index, to: m.index + m[0].length, text: ((m[2] || m[1]) ?? '').trim() });
  return out;
}

/** The empty `---` block some notes start with (Obsidian hides it as empty properties): where it ends, or 0. */
export function emptyFrontmatterEnd(doc: string): number {
  const m = /^---[ \t]*\r?\n(?:[ \t]*\r?\n)*---[ \t]*(?:\r?\n|$)/.exec(doc);
  return m ? m[0].length : 0;
}

export type CalloutColor = 'blue' | 'green' | 'amber' | 'red' | 'violet';

const CALLOUT_COLOR: Record<string, CalloutColor> = {
  note: 'blue', info: 'blue', abstract: 'blue', summary: 'blue', tldr: 'blue', todo: 'blue',
  tip: 'green', hint: 'green', important: 'green', success: 'green', check: 'green', done: 'green',
  warning: 'amber', caution: 'amber', attention: 'amber', question: 'amber', help: 'amber', faq: 'amber',
  danger: 'red', error: 'red', failure: 'red', fail: 'red', missing: 'red', bug: 'red',
};

/** First line of an Obsidian callout: `> [!note] Title`, with `+` or `-` for fold (shown open). The marker is `[!type]` plus the fold sign. */
export function findCallout(line: string): (Span & { type: string; color: CalloutColor }) | null {
  const m = /^(\s*>\s*)(\[!([\w-]+)\][+-]?)/.exec(line);
  if (!m) return null;
  const type = (m[3] ?? '').toLowerCase();
  return { from: (m[1] ?? '').length, to: (m[1] ?? '').length + (m[2] ?? '').length, type, color: CALLOUT_COLOR[type] ?? 'violet' };
}

/** Obsidian embeds: `![[name.png]]`, `![[name.png|caption]]` or `![[name.png|300]]` (a width). */
export function findWikiImages(line: string): (Span & { name: string; alt: string })[] {
  const out: (Span & { name: string; alt: string })[] = [];
  const re = /!\[\[([^\]|]+)(?:\|([^\]]*))?\]\]/g;
  for (let m = re.exec(line); m; m = re.exec(line)) out.push({ from: m.index, to: m.index + m[0].length, name: (m[1] ?? '').trim(), alt: m[2] ?? '' });
  return out;
}

const IMAGE_EXT: Record<string, string> = { 'image/png': 'png', 'image/jpeg': 'jpg', 'image/gif': 'gif', 'image/webp': 'webp' };

export function pastedImageName(d: Date, mime = 'image/png'): string {
  const s = d.toISOString().replace(/[-:]/g, '');
  return `pasted-${s.slice(0, 8)}-${s.slice(9, 15)}.${IMAGE_EXT[mime] ?? 'png'}`;
}
