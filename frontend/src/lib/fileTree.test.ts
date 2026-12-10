import { describe, expect, it } from 'vitest';
import { buildTree, nodeState, toggleNode } from './fileTree';

const items = [
  { id: 'f1', title: 'Tele', isFolder: true },
  { id: 'f2', title: 'Tele/Slide', isFolder: true },
  { id: 'a', title: 'Tele/Slide/a.pdf', isFolder: false },
  { id: 'b', title: 'Tele/Slide/b.md', isFolder: false },
  { id: 'c', title: 'Tele/c.md', isFolder: false },
  { id: 'd', title: 'Misc/d.md', isFolder: false }, // "Misc" has no entry: virtual folder
];

describe('buildTree', () => {
  it('puts folders before files and creates virtual folders', () => {
    const roots = buildTree(items);
    expect(roots.map((n) => n.name)).toEqual(['Misc', 'Tele']);
    const tele = roots[1];
    expect(tele.id).toBe('f1');
    expect(tele.children.map((n) => n.name)).toEqual(['Slide', 'c.md']);
    expect(roots[0].id).toBeNull();
  });
});

describe('selection', () => {
  const [misc, tele] = buildTree(items);
  const slide = tele.children[0];

  it('a real folder toggles its own id and clears descendants', () => {
    expect(toggleNode(slide, ['a'], 10)).toEqual(['f2']);
    expect(toggleNode(tele, ['a', 'c'], 10)).toEqual(['f1']);
    expect(toggleNode(tele, ['f1'], 10)).toEqual([]);
  });
  it('a virtual folder toggles all its files', () => {
    expect(toggleNode(misc, [], 10)).toEqual(['d']);
    expect(toggleNode(misc, ['d'], 10)).toEqual([]);
  });
  it('respects the maximum', () => {
    expect(toggleNode(tele.children[1], ['x1', 'x2'], 2)).toEqual(['x1', 'x2']);
  });
  it('reports checked, indeterminate and none', () => {
    expect(nodeState(slide, ['f2'])).toBe('checked');
    expect(nodeState(slide.children[0], ['f2'], true)).toBe('checked');
    expect(nodeState(slide, ['a'])).toBe('indeterminate');
    expect(nodeState(tele, ['a'])).toBe('indeterminate');
    expect(nodeState(tele, [])).toBe('none');
    expect(nodeState(misc, ['d'])).toBe('checked');
  });
});
