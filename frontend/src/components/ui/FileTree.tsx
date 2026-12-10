import { useEffect, useRef, useState } from 'react';
import { ChevronRight, File as FileIcon, Folder } from 'lucide-react';
import { buildTree, nodeState, toggleNode, type TreeItem, type TreeNode } from '@/lib/fileTree';
import { cn } from '@/lib/utils';

interface Props {
  items: TreeItem[];
  emptyText: string;
  expandAll?: boolean; // e.g. while a search is active
  /** Multi-select: folders carry a checkbox that selects everything inside. */
  selected?: string[];
  onChange?: (ids: string[]) => void;
  max?: number;
  disabled?: boolean;
  /** Single pick: a click on a file calls this; no checkboxes. */
  onPick?: (id: string) => void;
}

function Check({ state, ...rest }: { state: ReturnType<typeof nodeState> } & React.InputHTMLAttributes<HTMLInputElement>) {
  const ref = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (ref.current) ref.current.indeterminate = state === 'indeterminate';
  }, [state]);
  return <input ref={ref} type="checkbox" checked={state === 'checked'} className="size-3.5 shrink-0 accent-[var(--primary)]" {...rest} />;
}

function Row({ node, depth, covered, p, open, toggleOpen }: { node: TreeNode; depth: number; covered: boolean; p: Props; open: Set<string>; toggleOpen: (k: string) => void }) {
  const { selected = [], max = Infinity, disabled } = p;
  const state = nodeState(node, selected, covered);
  const isOpen = node.isFolder && (p.expandAll || open.has(node.key));
  const inherited = covered && !(node.id && selected.includes(node.id));
  const Icon = node.isFolder ? Folder : FileIcon;
  const label = (
    <>
      <Icon aria-hidden className="size-3.5 shrink-0 text-muted-foreground" />
      <span className="truncate">{node.name}</span>
    </>
  );
  return (
    <li>
      <div className={cn('flex items-center gap-1.5 px-2 py-1 text-xs hover:bg-accent/50', state === 'checked' && 'bg-accent')} style={{ paddingLeft: 8 + depth * 14 }}>
        {node.isFolder ? (
          <button type="button" aria-expanded={isOpen} aria-label={node.name} onClick={() => toggleOpen(node.key)} className="flex min-w-0 flex-1 items-center gap-1.5 text-left focus-visible:outline focus-visible:outline-1 focus-visible:outline-ring">
            <ChevronRight aria-hidden className={cn('size-3 shrink-0 transition-transform', isOpen && 'rotate-90')} />
            {label}
          </button>
        ) : p.onPick ? (
          <button type="button" onClick={() => p.onPick?.(node.id as string)} className="flex min-w-0 flex-1 items-center gap-1.5 pl-4 text-left focus-visible:outline focus-visible:outline-1 focus-visible:outline-ring">
            {label}
          </button>
        ) : (
          <label className="flex min-w-0 flex-1 cursor-pointer items-center gap-1.5 pl-4">{label}</label>
        )}
        {p.onPick ? null : (
          <Check
            state={state}
            aria-label={node.name}
            disabled={disabled || inherited || (state === 'none' && selected.length >= max)}
            onChange={() => p.onChange?.(toggleNode(node, selected, max))}
          />
        )}
      </div>
      {isOpen ? (
        <ul>
          {node.children.map((c) => (
            <Row key={c.key} node={c} depth={depth + 1} covered={covered || (node.id !== null && selected.includes(node.id))} p={p} open={open} toggleOpen={toggleOpen} />
          ))}
        </ul>
      ) : null}
    </li>
  );
}

/** One tree for every file picker: folders first and collapsible, a folder checkbox selects what is inside it. */
export function FileTree(props: Props) {
  const [open, setOpen] = useState<Set<string>>(new Set());
  const roots = buildTree(props.items);
  const toggleOpen = (k: string) =>
    setOpen((prev) => {
      const next = new Set(prev);
      if (!next.delete(k)) next.add(k);
      return next;
    });
  if (roots.length === 0) return <p className="px-2 py-1.5 text-xs text-muted-foreground">{props.emptyText}</p>;
  return (
    <ul>
      {roots.map((n) => (
        <Row key={n.key} node={n} depth={0} covered={false} p={props} open={open} toggleOpen={toggleOpen} />
      ))}
    </ul>
  );
}
