import type { FocusItem } from './api';

export interface ReasonTexts {
  lowAccuracy: string;
  overdueOne: string;
  overdueMany: string;
  weakExam: string;
  examSoonOne: string;
  examSoonMany: string;
  neverReviewedOne: string;
  neverReviewedMany: string;
}

export type ReadinessBand = 'none' | 'low' | 'mid' | 'high';

export const readinessBand = (v: number | null | undefined): ReadinessBand =>
  v === null || v === undefined ? 'none' : v < 50 ? 'low' : v < 75 ? 'mid' : 'high';

export const BAND_COLOR: Record<ReadinessBand, string> = {
  none: 'var(--muted-foreground)',
  low: 'hsl(0 70% 60%)',
  mid: 'hsl(40 90% 55%)',
  high: 'var(--lh-success)',
};

const fill = (s: string, n: number) => s.replace('{n}', String(Math.round(n)));

function reasonText(code: FocusItem['reasons'][number]['code'], n: number, x: ReasonTexts): string {
  const one = Math.round(n) === 1;
  switch (code) {
    case 'low_accuracy':
      return fill(x.lowAccuracy, n);
    case 'overdue':
      return fill(one ? x.overdueOne : x.overdueMany, n);
    case 'weak_exam':
      return fill(x.weakExam, n);
    case 'exam_soon':
      return fill(one ? x.examSoonOne : x.examSoonMany, n);
    case 'never_reviewed':
      return fill(one ? x.neverReviewedOne : x.neverReviewedMany, n);
  }
}

export type TopicLevel = 'new' | 'weak' | 'mid' | 'strong';

/** Never reviewed = new; otherwise by shrunk accuracy: under 60% weak, under 80% mid. */
export const topicLevel = (reviews: number, accuracy: number): TopicLevel =>
  reviews === 0 ? 'new' : accuracy < 0.6 ? 'weak' : accuracy < 0.8 ? 'mid' : 'strong';

export const LEVEL_COLOR: Record<TopicLevel, string> = {
  new: 'var(--muted-foreground)',
  weak: 'hsl(0 70% 60%)',
  mid: 'hsl(40 90% 55%)',
  strong: 'var(--lh-success)',
};

const LEVEL_ORDER: Record<TopicLevel, number> = { weak: 0, mid: 1, strong: 2, new: 3 };

/** Weakest first, then lower accuracy first; never-studied topics last. */
export const sortTopics = <T extends { reviews: number; accuracy: number }>(topics: T[]): T[] =>
  [...topics].sort(
    (a, b) =>
      LEVEL_ORDER[topicLevel(a.reviews, a.accuracy)] - LEVEL_ORDER[topicLevel(b.reviews, b.accuracy)] ||
      a.accuracy - b.accuracy,
  );

export interface FocusGroup {
  key: string;
  areaFolderId: string | null;
  areaName: string;
  items: FocusItem[];
}

/** One group per subject (area), in the order of the first item (the backend ranks them). */
export function groupFocus(items: FocusItem[]): FocusGroup[] {
  const groups = new Map<string, FocusGroup>();
  for (const item of items) {
    const key = item.areaFolderId ?? 'none';
    const group = groups.get(key) ?? { key, areaFolderId: item.areaFolderId ?? null, areaName: item.areaName, items: [] };
    group.items.push(item);
    groups.set(key, group);
  }
  return [...groups.values()];
}

/** "Topic: reason, reason" for one tag inside its subject card. */
export function focusTopicLine(item: FocusItem, x: ReasonTexts): string {
  if (item.reasons.length === 0) return item.tag;
  return `${item.tag}: ${item.reasons.map((r) => reasonText(r.code, r.value, x)).join(', ')}`;
}
