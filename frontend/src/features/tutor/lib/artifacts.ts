// Interactive artifacts: a fenced block with info string `artifact` holds a complete HTML page the model wrote.
export const ARTIFACT_MAX_CHARS = 40000;

export const ARTIFACT_CSP =
  "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; font-src data:; media-src data:; connect-src 'none'; form-action 'none'; base-uri 'none'";

export interface ArtifactSplit {
  before: string;
  html: string;
  after: string;
  closed: true;
}

const OPEN = /^```artifact[ \t]*\r?\n/m;
const CLOSE = /^```[ \t]*(?:\r?\n|$)/m;

/** The first closed artifact block, or null (normal code, unclosed block). Later artifact blocks stay in `after` as code. */
export function splitArtifact(text: string): ArtifactSplit | null {
  const open = OPEN.exec(text);
  if (!open) return null;
  const bodyStart = open.index + open[0].length;
  const close = CLOSE.exec(text.slice(bodyStart));
  if (!close) return null;
  return {
    before: text.slice(0, open.index),
    html: text.slice(bodyStart, bodyStart + close.index).replace(/\r?\n$/, ''),
    after: text.slice(bodyStart + close.index + close[0].length - (close[0].endsWith('\n') ? 1 : 0)),
    closed: true,
  };
}

/** The injected CSP comes first; a later meta in the model page can only narrow it (policies intersect). */
export function buildSrcDoc(html: string): string {
  const body = html.replace(/^\s*<!doctype[^>]*>/i, '');
  return `<!doctype html><meta http-equiv="Content-Security-Policy" content="${ARTIFACT_CSP}">${body}`;
}
