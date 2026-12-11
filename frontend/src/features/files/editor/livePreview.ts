import { HighlightStyle, syntaxHighlighting, syntaxTree } from '@codemirror/language';
import { EditorState, Facet, type Extension, type Range, StateField } from '@codemirror/state';
import { Decoration, type DecorationSet, EditorView, WidgetType } from '@codemirror/view';
import { tags } from '@lezer/highlight';
import katex from 'katex';
import 'katex/dist/katex.min.css';
import { renderMermaidInto } from '@/lib/mermaid';
import { findImages, findInlineMath, findMathBlocks, emptyFrontmatterEnd, findCallout, findWikiImages, findWikiLinks, type Span } from './syntax';
import { resolveWikiImage } from '../wikiImages';

/** Text shown when a Mermaid source is invalid (localized by the caller). */
export const previewLabels = Facet.define<string, string>({ combine: (v) => v[0] ?? 'Invalid diagram' });

type Kind = 'math-block' | 'math-inline' | 'mermaid' | 'image' | 'wiki-image' | 'callout-label' | 'wiki-link';

class Rendered extends WidgetType {
  constructor(
    readonly kind: Kind,
    readonly source: string,
    readonly alt = '',
  ) {
    super();
  }
  eq(o: Rendered) {
    return o.kind === this.kind && o.source === this.source && o.alt === this.alt;
  }
  toDOM(view: EditorView) {
    const block = this.kind === 'math-block' || this.kind === 'mermaid';
    const el = document.createElement(block ? 'div' : 'span');
    if (this.kind === 'mermaid') {
      el.className = 'cm-lp-mermaid';
      void renderMermaidInto(el, this.source, view.state.facet(previewLabels));
    } else if (this.kind === 'wiki-link') {
      el.className = 'cm-lp-wikilink';
      el.textContent = this.source;
    } else if (this.kind === 'callout-label') {
      el.className = 'cm-lp-callout-label';
      el.textContent = this.source.charAt(0).toUpperCase() + this.source.slice(1);
    } else if (this.kind === 'wiki-image') {
      // Looked up by name among the user's images, as Obsidian does. Not found: the raw text stays visible.
      el.textContent = `![[${this.source}]]`;
      void resolveWikiImage(this.source).then((src) => {
        if (!src) return;
        const img = document.createElement('img');
        img.src = src;
        img.alt = this.alt;
        img.className = 'cm-lp-img';
        const width = /^(\d+)(?:x\d+)?$/.exec(this.alt)?.[1];
        if (width) img.style.width = `${width}px`;
        el.replaceChildren(img);
        el.classList.add('cm-lp-imgwrap');
        el.dataset.name = this.source;
      });
    } else if (this.kind === 'image') {
      const img = document.createElement('img');
      img.src = this.source;
      img.alt = this.alt;
      img.className = 'cm-lp-img';
      el.append(img);
      el.classList.add('cm-lp-imgwrap');
      el.dataset.name = this.alt || this.source;
    } else {
      // katex escapes the expression; trust false blocks \href, \url and friends.
      el.innerHTML = katex.renderToString(this.source, { displayMode: block, throwOnError: false, trust: false });
      el.className = block ? 'cm-lp-math-block' : 'cm-lp-math-inline';
    }
    // A click on the rendered piece opens its source for editing.
    el.addEventListener('mousedown', (e) => {
      e.preventDefault();
      view.dispatch({ selection: { anchor: view.posAtDOM(el) } });
      view.focus();
    });
    return el;
  }
  ignoreEvent() {
    return true;
  }
}

const hide = Decoration.replace({});
const line = (cls: string, attrs?: Record<string, string>) => Decoration.line({ class: cls, attributes: attrs });
const mark = (cls: string) => Decoration.mark({ class: cls });
const widget = (w: Rendered, block: boolean) => Decoration.replace({ widget: w, block });

const MARKS = new Set(['HeaderMark', 'EmphasisMark', 'CodeMark', 'CodeInfo', 'LinkMark', 'URL', 'QuoteMark']);
const MARK_CLASS: Record<string, string> = {
  StrongEmphasis: 'cm-lp-strong',
  Emphasis: 'cm-lp-em',
  InlineCode: 'cm-lp-code',
  Link: 'cm-lp-link',
  Strikethrough: 'cm-lp-strike',
};

const inside = (spans: Span[], pos: number) => spans.some((s) => pos >= s.from && pos < s.to);

/** Styles markdown while typing; shows rendered math, diagrams and images where the cursor is not. */
function build(state: EditorState): DecorationSet {
  const out: Range<Decoration>[] = [];
  const doc = state.doc;
  const touched = (s: Span) => state.selection.ranges.some((r) => r.from <= s.to && r.to >= s.from);
  const active = new Set<number>();
  for (const r of state.selection.ranges) {
    for (let n = doc.lineAt(r.from).number; n <= doc.lineAt(r.to).number; n++) active.add(n);
  }

  const fences: Span[] = [];
  syntaxTree(state).iterate({ enter: (n) => (n.name === 'FencedCode' ? (fences.push({ from: n.from, to: n.to }), false) : undefined) });

  // Spans with their own rendering: markdown styling is skipped inside them.
  const raw: Span[] = [];
  const calloutMarks: Span[] = [];
  const text = doc.toString();
  const lines = text.split('\n');
  const fmEnd = emptyFrontmatterEnd(text);
  if (fmEnd > 0) {
    // Hidden, as Obsidian does with empty properties; a cursor at position 0 (the editor's start) does not reveal it.
    // Not in `raw`: that would skip the whole document node and with it every other style.
    const span = { from: 0, to: Math.min(fmEnd, doc.length) };
    calloutMarks.push(span);
    if (!state.selection.ranges.some((r) => r.from > 0 && r.from < span.to)) out.push(Decoration.replace({}).range(span.from, span.to));
  }
  for (const b of findMathBlocks(lines)) {
    const span = { from: doc.line(b.start + 1).from, to: doc.line(b.end + 1).to };
    raw.push(span);
    if (!touched(span)) out.push(widget(new Rendered('math-block', b.expr), true).range(span.from, span.to));
  }
  for (let n = 1; n <= doc.lines; n++) {
    const l = doc.line(n);
    if (inside(fences, l.from) || inside(raw, l.from)) continue;
    const found = [
      ...findInlineMath(l.text).map((m) => ({ ...m, w: new Rendered('math-inline', m.expr) })),
      ...findImages(l.text).map((m) => ({ ...m, w: new Rendered('image', m.src, m.alt) })),
      ...findWikiImages(l.text).map((m) => ({ ...m, w: new Rendered('wiki-image', m.name, m.alt) })),
      ...findWikiLinks(l.text).map((m) => ({ ...m, w: new Rendered('wiki-link', m.text) })),
    ];
    // The marker is not in `raw`: its paragraph starts there, and the quote marks of the lines below must still be hidden.
    const callout = findCallout(l.text);
    if (callout) {
      const span = { from: l.from + callout.from, to: l.from + callout.to };
      calloutMarks.push(span);
      if (!touched(span)) out.push(widget(new Rendered('callout-label', callout.type), false).range(span.from, span.to));
    }
    for (const m of found) {
      const span = { from: l.from + m.from, to: l.from + m.to };
      raw.push(span);
      if (!touched(span)) out.push(widget(m.w, false).range(span.from, span.to));
    }
  }

  syntaxTree(state).iterate({
    enter: (node) => {
      const name = node.name;
      if (inside(raw, node.from) || calloutMarks.some((s) => node.from >= s.from && node.to <= s.to)) return false;
      if (name === 'FencedCode') {
        const info = node.node.getChild('CodeInfo');
        const lang = info ? doc.sliceString(info.from, info.to).trim() : '';
        if (lang === 'mermaid' && !touched(node)) {
          const body = node.node.getChild('CodeText');
          out.push(widget(new Rendered('mermaid', body ? doc.sliceString(body.from, body.to) : ''), true).range(node.from, node.to));
          return false;
        }
        const first = doc.lineAt(node.from).number;
        const last = doc.lineAt(node.to).number;
        for (let n = first; n <= last; n++) {
          const cls = `cm-lp-fence${n === first ? ' cm-lp-fence-first' : ''}${n === last ? ' cm-lp-fence-last' : ''}`;
          out.push(line(cls, n === first && lang ? { 'data-lang': lang } : undefined).range(doc.line(n).from));
        }
        return;
      }
      const heading = /^ATXHeading([1-6])$/.exec(name);
      if (heading) out.push(line(`cm-lp-h cm-lp-h${heading[1]}`).range(doc.lineAt(node.from).from));
      else if (name === 'Blockquote') {
        const firstLine = doc.lineAt(node.from);
        const callout = findCallout(firstLine.text);
        const cls = callout ? `cm-lp-quote cm-lp-callout cm-lp-callout-${callout.color}` : 'cm-lp-quote';
        for (let n = firstLine.number; n <= doc.lineAt(node.to).number; n++) out.push(line(cls).range(doc.line(n).from));
      } else if (MARK_CLASS[name] && node.to > node.from) out.push(mark(MARK_CLASS[name]!).range(node.from, node.to));
      if (MARKS.has(name) && node.to > node.from && !active.has(doc.lineAt(node.from).number)) {
        // The space after "#" or ">" goes with the mark.
        const end = (name === 'HeaderMark' || name === 'QuoteMark') && doc.sliceString(node.to, node.to + 1) === ' ' ? node.to + 1 : node.to;
        out.push(hide.range(node.from, end));
      }
    },
  });
  return Decoration.set(out, true);
}

// Block widgets must come from a state field, not from a view plugin.
const previewField = StateField.define<DecorationSet>({
  create: build,
  update: (value, tr) => (tr.docChanged || tr.selection || syntaxTree(tr.state) !== syntaxTree(tr.startState) ? build(tr.state) : value),
  provide: (f) => EditorView.decorations.from(f),
});

const codeStyle = HighlightStyle.define([
  { tag: [tags.keyword, tags.controlKeyword, tags.modifier], color: '#c4a7ff' },
  { tag: [tags.string, tags.special(tags.string)], color: '#9ece8a' },
  { tag: [tags.number, tags.bool, tags.null], color: '#f0a56b' },
  { tag: [tags.comment, tags.lineComment, tags.blockComment], color: '#7d8590', fontStyle: 'italic' },
  { tag: [tags.function(tags.variableName), tags.propertyName], color: '#7cb7ff' },
  { tag: [tags.typeName, tags.className], color: '#e5c07b' },
  { tag: tags.operator, color: '#8fd3d0' },
]);

export const livePreview: Extension = [
  previewField,
  syntaxHighlighting(codeStyle),
  EditorView.theme(
    {
      '&': { color: 'var(--foreground)', backgroundColor: 'transparent', fontSize: '16px', minHeight: '60vh' },
      '&.cm-focused': { outline: 'none' },
      '.cm-scroller': { fontFamily: 'inherit', lineHeight: '1.7', overflow: 'visible' },
      '.cm-content': { padding: '8px 0 40vh', caretColor: 'var(--foreground)', minHeight: '60vh' },
      '.cm-cursor': { borderLeftColor: 'var(--foreground)' },
      '&.cm-focused .cm-selectionBackground, .cm-selectionBackground': { backgroundColor: 'var(--accent)' },
      '.cm-lp-h': { fontWeight: '600' },
      '.cm-lp-h1': { fontSize: '1.7em' },
      '.cm-lp-h2': { fontSize: '1.4em' },
      '.cm-lp-h3': { fontSize: '1.2em' },
      '.cm-lp-strong': { fontWeight: '700', color: 'var(--lh-ink-strong)' },
      '.cm-lp-em': { fontStyle: 'italic' },
      '.cm-lp-strike': { textDecoration: 'line-through' },
      '.cm-lp-code': { fontFamily: 'ui-monospace, monospace', backgroundColor: 'var(--accent)', borderRadius: '4px', padding: '0 3px' },
      '.cm-lp-link': { color: 'var(--lh-accent)', textDecoration: 'underline' },
      '.cm-lp-quote': { borderLeft: '3px solid var(--border)', paddingLeft: '10px', color: 'var(--muted-foreground)' },
      '.cm-lp-callout': { borderLeftWidth: '4px', borderLeftColor: 'var(--cl)', color: 'inherit' },
      '.cm-lp-callout-blue': { '--cl': '#4f8ff7' },
      '.cm-lp-callout-green': { '--cl': '#3fb27f' },
      '.cm-lp-callout-amber': { '--cl': '#e0a030' },
      '.cm-lp-callout-red': { '--cl': '#e5534b' },
      '.cm-lp-callout-violet': { '--cl': '#9b7bd8' },
      '.cm-lp-wikilink': { color: 'var(--lh-accent)' },
      '.cm-lp-callout-label': { fontWeight: '700', color: 'var(--cl)' },
      '.cm-lp-fence': { fontFamily: 'ui-monospace, monospace', fontSize: '0.9em', backgroundColor: 'var(--card)', padding: '0 12px', borderLeft: '1px solid var(--border)', borderRight: '1px solid var(--border)' },
      '.cm-lp-fence-first': { borderTop: '1px solid var(--border)', borderTopLeftRadius: '8px', borderTopRightRadius: '8px', paddingTop: '4px', position: 'relative' },
      '.cm-lp-fence-last': { borderBottom: '1px solid var(--border)', borderBottomLeftRadius: '8px', borderBottomRightRadius: '8px', paddingBottom: '4px' },
      '.cm-lp-fence-first[data-lang]::before': { content: 'attr(data-lang)', display: 'block', fontSize: '0.75em', color: 'var(--muted-foreground)' },
      '.cm-lp-math-block': { textAlign: 'center', padding: '4px 0', overflowX: 'auto', cursor: 'text' },
      '.cm-lp-math-inline': { cursor: 'text' },
      '.cm-lp-mermaid': { display: 'flex', justifyContent: 'center', padding: '8px 0', overflowX: 'auto', cursor: 'text' },
      '.cm-lp-img': { maxWidth: '100%', borderRadius: '8px', verticalAlign: 'middle' },
      '.cm-tooltip': { backgroundColor: 'var(--popover)', color: 'var(--popover-foreground)', border: '1px solid var(--border)', borderRadius: 'var(--radius)' },
      '.cm-tooltip-autocomplete ul li[aria-selected]': { backgroundColor: 'var(--accent)', color: 'var(--accent-foreground)' },
    },
    { dark: true },
  ),
];
