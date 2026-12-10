import { describe, expect, it } from 'vitest';
import type { FocusItem } from './api';
import { groupFocus } from './lib';

const item = (tag: string, areaFolderId: string | null): FocusItem => ({ areaFolderId, areaName: 'Tlc', tag, priority: 1, confidence: 'ok', reasons: [] });

describe('groupFocus', () => {
  it('merges tags of the same subject in rank order', () => {
    const groups = groupFocus([item('a', 'x'), item('b', null), item('c', 'x')]);
    expect(groups.map((g) => g.key)).toEqual(['x', 'none']);
    expect(groups[0]?.items.map((i) => i.tag)).toEqual(['a', 'c']);
  });
});
