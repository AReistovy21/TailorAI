import { syntaxTree } from '@codemirror/language';
import { type Extension, type Range } from '@codemirror/state';
import { Decoration, type DecorationSet, EditorView, ViewPlugin, type ViewUpdate } from '@codemirror/view';

const hide = Decoration.replace({});
const line = (cls: string) => Decoration.line({ class: cls });
const mark = (cls: string) => Decoration.mark({ class: cls });

const MARKS = new Set(['HeaderMark', 'EmphasisMark', 'CodeMark', 'LinkMark', 'URL', 'QuoteMark']);
const MARK_CLASS: Record<string, string> = {
  StrongEmphasis: 'cm-lp-strong',
  Emphasis: 'cm-lp-em',
  InlineCode: 'cm-lp-code',
  Link: 'cm-lp-link',
  Strikethrough: 'cm-lp-strike',
};

/** Styles markdown while typing; hides the markup characters on lines the cursor is not on. */
function build(view: EditorView): DecorationSet {
  const out: Range<Decoration>[] = [];
  const doc = view.state.doc;
  const active = new Set<number>();
  for (const r of view.state.selection.ranges) {
    for (let n = doc.lineAt(r.from).number; n <= doc.lineAt(r.to).number; n++) active.add(n);
  }
  for (const { from, to } of view.visibleRanges) {
    syntaxTree(view.state).iterate({
      from,
      to,
      enter: (node) => {
        const name = node.name;
        const heading = /^ATXHeading([1-6])$/.exec(name);
        if (heading) out.push(line(`cm-lp-h cm-lp-h${heading[1]}`).range(doc.lineAt(node.from).from));
        else if (name === 'Blockquote') {
          for (let n = doc.lineAt(node.from).number; n <= doc.lineAt(node.to).number; n++) out.push(line('cm-lp-quote').range(doc.line(n).from));
        } else if (name === 'FencedCode') {
          for (let n = doc.lineAt(node.from).number; n <= doc.lineAt(node.to).number; n++) out.push(line('cm-lp-fence').range(doc.line(n).from));
        } else if (MARK_CLASS[name] && node.to > node.from) out.push(mark(MARK_CLASS[name]!).range(node.from, node.to));
        if (MARKS.has(name) && node.to > node.from && !active.has(doc.lineAt(node.from).number)) {
          // The space after "#" or ">" goes with the mark.
          const end = (name === 'HeaderMark' || name === 'QuoteMark') && doc.sliceString(node.to, node.to + 1) === ' ' ? node.to + 1 : node.to;
          out.push(hide.range(node.from, end));
        }
      },
    });
  }
  return Decoration.set(out, true);
}

export const livePreview: Extension = [
  ViewPlugin.fromClass(
    class {
      decorations: DecorationSet;
      constructor(view: EditorView) {
        this.decorations = build(view);
      }
      update(u: ViewUpdate) {
        if (u.docChanged || u.selectionSet || u.viewportChanged) this.decorations = build(u.view);
      }
    },
    { decorations: (p) => p.decorations },
  ),
  EditorView.theme(
    {
      '&': { color: 'var(--foreground)', backgroundColor: 'var(--card)', fontSize: '15px' },
      '&.cm-focused': { outline: '1px solid var(--ring)' },
      '.cm-content': { fontFamily: 'inherit', padding: '12px 16px', caretColor: 'var(--foreground)', minHeight: '20rem' },
      '.cm-scroller': { maxHeight: '36rem' },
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
      '.cm-lp-fence': { fontFamily: 'ui-monospace, monospace', backgroundColor: 'var(--background)' },
      '.cm-tooltip': { backgroundColor: 'var(--popover)', color: 'var(--popover-foreground)', border: '1px solid var(--border)', borderRadius: 'var(--radius)' },
      '.cm-tooltip-autocomplete ul li[aria-selected]': { backgroundColor: 'var(--accent)', color: 'var(--accent-foreground)' },
    },
    { dark: true },
  ),
];
