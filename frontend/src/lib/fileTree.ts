export interface TreeItem {
  id: string;
  title: string; // path with "/" separators
  isFolder: boolean;
}

export interface TreeNode {
  key: string; // full path
  name: string;
  id: string | null; // null: folder implied by a path, not an entry
  isFolder: boolean;
  children: TreeNode[];
}

export type NodeState = 'checked' | 'indeterminate' | 'none';

/** Folders first, then files, each sorted by name; folders missing from `items` are created from the paths. */
export function buildTree(items: TreeItem[]): TreeNode[] {
  const roots: TreeNode[] = [];
  const byKey = new Map<string, TreeNode>();
  const node = (key: string, name: string, isFolder: boolean, parent: TreeNode | undefined): TreeNode => {
    let n = byKey.get(key);
    if (!n) {
      n = { key, name, id: null, isFolder, children: [] };
      byKey.set(key, n);
      (parent ? parent.children : roots).push(n);
    }
    return n;
  };
  for (const item of items) {
    const parts = item.title.split('/');
    let parent: TreeNode | undefined;
    parts.forEach((name, i) => {
      const last = i === parts.length - 1;
      parent = node(parts.slice(0, i + 1).join('/'), name, !last || item.isFolder, parent);
      if (last) parent.id = item.id;
    });
  }
  const sort = (list: TreeNode[]) => {
    list.sort((a, b) => Number(b.isFolder) - Number(a.isFolder) || a.name.localeCompare(b.name));
    list.forEach((n) => sort(n.children));
  };
  sort(roots);
  return roots;
}

const files = (n: TreeNode): string[] => (n.id && !n.isFolder ? [n.id] : []).concat(...n.children.map(files));
const allIds = (n: TreeNode): string[] => (n.id ? [n.id] : []).concat(...n.children.map(allIds));

/** `covered`: an ancestor folder is selected, so everything below counts as selected. */
export function nodeState(n: TreeNode, selected: string[], covered = false): NodeState {
  if (covered || (n.id !== null && selected.includes(n.id))) return 'checked';
  const below = files(n);
  if (n.isFolder && below.length > 0 && below.every((f) => selected.includes(f))) return 'checked';
  return allIds(n).some((i) => selected.includes(i)) ? 'indeterminate' : 'none';
}

/** A folder with an entry selects its own id (the backend expands it); an implied folder selects its files. */
export function toggleNode(n: TreeNode, selected: string[], max: number): string[] {
  const own = n.isFolder && n.id === null ? files(n) : [n.id as string];
  const rest = selected.filter((s) => !allIds(n).includes(s));
  if (nodeState(n, selected) === 'checked') return rest;
  const next = [...rest, ...own];
  return next.length > max ? selected : next;
}
