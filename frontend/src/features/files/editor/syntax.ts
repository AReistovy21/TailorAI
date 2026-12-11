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
