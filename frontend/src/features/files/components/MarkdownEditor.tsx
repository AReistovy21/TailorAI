import { autocompletion, type CompletionContext, type CompletionResult } from '@codemirror/autocomplete';
import { defaultKeymap, history, historyKeymap } from '@codemirror/commands';
import { markdown } from '@codemirror/lang-markdown';
import { languages } from '@codemirror/language-data';
import { EditorSelection, EditorState } from '@codemirror/state';
import { EditorView, keymap } from '@codemirror/view';
import { useEffect, useRef } from 'react';
import { livePreview, previewLabels } from '../editor/livePreview';
import { filterSlash, slashQueryBefore } from '../editor/slash';

interface Props {
  initial: string;
  ariaLabel: string;
  /** Localized labels of the slash menu, by command id. */
  slashLabels: Record<string, string>;
  mermaidError: string;
  onChange: (doc: string) => void;
  onSave: () => void;
  /** Uploads a pasted or dropped image; resolves to the markdown to insert, or null when it failed. */
  onImage: (file: File) => Promise<string | null>;
  /** Called once with a getter for the current text, so Save always sends the editor's content. */
  onReady?: (getDoc: () => string) => void;
  /** Shows only the name of each image instead of the picture. */
  hideImages?: boolean;
}

const wrap = (mark: string) => (view: EditorView) => {
  view.dispatch(
    view.state.changeByRange((r) => ({
      changes: [{ from: r.from, insert: mark }, { from: r.to, insert: mark }],
      range: EditorSelection.range(r.from + mark.length, r.to + mark.length),
    })),
  );
  return true;
};

const imageOf = (files: FileList | null | undefined) => Array.from(files ?? []).find((f) => f.type.startsWith('image/'));

export function MarkdownEditor({ initial, ariaLabel, slashLabels, mermaidError, onChange, onSave, onImage, onReady, hideImages }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const viewRef = useRef<EditorView | null>(null);
  const cb = useRef({ onChange, onSave, onImage, slashLabels });
  cb.current = { onChange, onSave, onImage, slashLabels };

  useEffect(() => {
    if (!host.current) return;
    const slash = (ctx: CompletionContext): CompletionResult | null => {
      const line = ctx.state.doc.lineAt(ctx.pos);
      const hit = slashQueryBefore(line.text.slice(0, ctx.pos - line.from));
      if (!hit) return null;
      const labels = cb.current.slashLabels;
      return {
        from: line.from + hit.offset,
        filter: false,
        options: filterSlash(hit.query, labels).map((c) => ({
          label: labels[c.id] ?? c.id,
          apply: (view, _c, from, to) =>
            view.dispatch({ changes: { from, to, insert: c.insert }, selection: { anchor: from + (c.cursor ?? c.insert.length) } }),
        })),
      };
    };
    const insertImage = async (view: EditorView, file: File, at: number) => {
      const md = await cb.current.onImage(file);
      if (md === null) return;
      const pos = Math.min(at, view.state.doc.length);
      // An image goes on its own line, so it never glues itself to a fence or a sentence.
      const line = view.state.doc.lineAt(pos);
      const text = (line.text.trim() ? '\n' : '') + md + '\n';
      view.dispatch({ changes: { from: pos, insert: text }, selection: { anchor: pos + text.length } });
    };
    const view = new EditorView({
      parent: host.current,
      state: EditorState.create({
        doc: initial,
        extensions: [
          history(),
          markdown({ codeLanguages: languages }),
          EditorView.lineWrapping,
          autocompletion({ override: [slash], icons: false }),
          keymap.of([
            { key: 'Mod-s', preventDefault: true, run: () => (cb.current.onSave(), true) },
            { key: 'Mod-b', run: wrap('**') },
            { key: 'Mod-i', run: wrap('*') },
            ...defaultKeymap,
            ...historyKeymap, // Ctrl+Z undo; Ctrl+Y and Ctrl+Shift+Z redo
          ]),
          EditorView.domEventHandlers({
            paste: (e, v) => {
              const file = imageOf(e.clipboardData?.files);
              if (!file) return false;
              e.preventDefault();
              void insertImage(v, file, v.state.selection.main.head);
              return true;
            },
            drop: (e, v) => {
              const file = imageOf(e.dataTransfer?.files);
              if (!file) return false;
              e.preventDefault();
              void insertImage(v, file, v.posAtCoords({ x: e.clientX, y: e.clientY }) ?? v.state.selection.main.head);
              return true;
            },
          }),
          EditorView.contentAttributes.of({ 'aria-label': ariaLabel, 'aria-multiline': 'true' }),
          EditorView.updateListener.of((u) => u.docChanged && cb.current.onChange(u.state.doc.toString())),
          previewLabels.of(mermaidError),
          livePreview,
        ],
      }),
    });
    viewRef.current = view;
    onReady?.(() => view.state.doc.toString());
    return () => view.destroy();
    // The editor is created once per document; later prop changes go through refs.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // The whole page is the writing surface: a click outside the text column focuses the end.
  const focusEnd = () => {
    const view = viewRef.current;
    if (!view) return;
    view.dispatch({ selection: { anchor: view.state.doc.length } });
    view.focus();
  };

  return (
    <div className="min-h-[calc(100vh-9rem)] cursor-text" onMouseDown={(e) => e.target === e.currentTarget && (e.preventDefault(), focusEnd())}>
      <div
        ref={host}
        className={`mx-auto max-w-[800px]${hideImages ? ' [&_.cm-lp-img]:hidden [&_.cm-lp-imgwrap::before]:content-[attr(data-name)] [&_.cm-lp-imgwrap::before]:text-sm [&_.cm-lp-imgwrap::before]:text-muted-foreground' : ''}`}
      />
    </div>
  );
}
