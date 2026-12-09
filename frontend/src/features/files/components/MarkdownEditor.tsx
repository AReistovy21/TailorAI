import { autocompletion, type CompletionContext, type CompletionResult } from '@codemirror/autocomplete';
import { defaultKeymap, history, historyKeymap } from '@codemirror/commands';
import { markdown } from '@codemirror/lang-markdown';
import { EditorSelection, EditorState } from '@codemirror/state';
import { EditorView, keymap } from '@codemirror/view';
import { useEffect, useRef } from 'react';
import { livePreview } from '../editor/livePreview';
import { filterSlash, slashQueryBefore } from '../editor/slash';

interface Props {
  initial: string;
  ariaLabel: string;
  /** Localized labels of the slash menu, by command id. */
  slashLabels: Record<string, string>;
  onChange: (doc: string) => void;
  onSave: () => void;
  /** Called once with a getter for the current text, so Save always sends the editor's content. */
  onReady?: (getDoc: () => string) => void;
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

export function MarkdownEditor({ initial, ariaLabel, slashLabels, onChange, onSave, onReady }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const cb = useRef({ onChange, onSave, slashLabels });
  cb.current = { onChange, onSave, slashLabels };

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
    const view = new EditorView({
      parent: host.current,
      state: EditorState.create({
        doc: initial,
        extensions: [
          history(),
          markdown(),
          EditorView.lineWrapping,
          autocompletion({ override: [slash], icons: false }),
          keymap.of([
            { key: 'Mod-s', preventDefault: true, run: () => (cb.current.onSave(), true) },
            { key: 'Mod-b', run: wrap('**') },
            { key: 'Mod-i', run: wrap('*') },
            ...defaultKeymap,
            ...historyKeymap,
          ]),
          EditorView.contentAttributes.of({ 'aria-label': ariaLabel, 'aria-multiline': 'true' }),
          EditorView.updateListener.of((u) => u.docChanged && cb.current.onChange(u.state.doc.toString())),
          livePreview,
        ],
      }),
    });
    onReady?.(() => view.state.doc.toString());
    return () => view.destroy();
    // The editor is created once per document; later prop changes go through refs.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return <div ref={host} className="overflow-hidden rounded-xl border" />;
}
