import type { Grade } from './api';

const KEY_GRADES: Record<string, Grade> = { '1': 'again', '2': 'hard', '3': 'good', '4': 'easy' };

/** Keyboard shortcut (1-4) to grade; null for any other key. */
export const keyToGrade = (key: string): Grade | null => KEY_GRADES[key] ?? null;

export interface DeckInfo {
  areaFolderId: string | null;
  total: number;
  due: number;
}

/** Deck name: the study area's name, or `fallback` for the null deck and for a deleted area. */
export function deckLabel(areaFolderId: string | null, areas: { folderId: string; name: string }[], fallback: string): string {
  return areas.find((a) => a.folderId === areaFolderId)?.name ?? fallback;
}

/** Decks with cards first by due count, then by name. */
export function sortDecks(decks: DeckInfo[], label: (d: DeckInfo) => string): DeckInfo[] {
  return [...decks].sort((a, b) => b.due - a.due || label(a).localeCompare(label(b)));
}

/** Distance in px a drag must pass to grade the card, and the smaller one that tints the border. */
export const SWIPE_GRADE_PX = 110;
export const SWIPE_TINT_PX = 24;

/** Grade for a drag of (dx, dy): right good, left again, up hard; down or too short gives null. */
export function swipeGrade(dx: number, dy: number, min: number): Grade | null {
  if (Math.abs(dx) >= Math.abs(dy)) {
    if (Math.abs(dx) < min) return null;
    return dx > 0 ? 'good' : 'again';
  }
  return dy < -min ? 'hard' : null;
}
