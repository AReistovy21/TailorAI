import type { StudyEvent } from './api';

export interface GridCell {
  date: string;
  day: number;
  inMonth: boolean;
}

const pad = (n: number) => String(n).padStart(2, '0');

/** Local calendar date as YYYY-MM-DD (never toISOString: that shifts by the UTC offset). */
export const isoDate = (d: Date): string => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

/** Whole weeks (Monday first) covering the month; `month` is 0-based. */
export function buildMonthGrid(year: number, month: number): GridCell[][] {
  const lead = (new Date(year, month, 1).getDay() + 6) % 7;
  const days = new Date(year, month + 1, 0).getDate();
  const weeks = Math.ceil((lead + days) / 7);
  const rows: GridCell[][] = [];
  for (let w = 0; w < weeks; w++) {
    const row: GridCell[] = [];
    for (let c = 0; c < 7; c++) {
      const d = new Date(year, month, 1 - lead + w * 7 + c);
      row.push({ date: isoDate(d), day: d.getDate(), inMonth: d.getMonth() === month });
    }
    rows.push(row);
  }
  return rows;
}

export function shiftMonth(year: number, month: number, delta: number): { year: number; month: number } {
  const d = new Date(year, month + delta, 1);
  return { year: d.getFullYear(), month: d.getMonth() };
}

export const percentLabel = (percent: number | null): string => (percent === null ? '—' : `${percent}%`);

/** Events by date; inside a day the untimed ones come first, then by time. */
export function groupEventsByDay(events: StudyEvent[]): Record<string, StudyEvent[]> {
  const out: Record<string, StudyEvent[]> = {};
  for (const e of events) (out[e.date] ??= []).push(e);
  for (const list of Object.values(out)) list.sort((a, b) => (a.time ?? '').localeCompare(b.time ?? ''));
  return out;
}

/** One colour per area, from the theme variables, stable by position in the area list. */
const PALETTE = ['var(--lh-success)', 'var(--lh-warning)', 'var(--lh-error)', 'var(--primary)', 'var(--lh-accent)'];
export const areaColor = (index: number): string => PALETTE[(index < 0 ? PALETTE.length - 1 : index) % PALETTE.length] ?? PALETTE[0]!;

export type ExamType = 'choice' | 'open' | 'mixed' | 'simulation';
export const EXAM_TYPES: ExamType[] = ['choice', 'open', 'mixed', 'simulation'];

export const examTypeKinds = (type: ExamType): ('multiple_choice' | 'open')[] =>
  type === 'choice' ? ['multiple_choice'] : type === 'open' ? ['open'] : ['multiple_choice', 'open'];

/** The simulation copies a real exam, so it needs at least one past exam. */
export const examTypeNeedsMould = (type: ExamType): boolean => type === 'simulation';

export interface SourceItem {
  id: string;
  title: string; // relative path
  isFolder: boolean;
}

/** Items under `<areaPath>/` unless `showAll`; then a case-insensitive search on the path. */
export function filterSources(items: SourceItem[], areaPath: string, showAll: boolean, query: string): SourceItem[] {
  const q = query.trim().toLowerCase();
  return items.filter((i) => (showAll || i.title.startsWith(`${areaPath}/`)) && (q === '' || i.title.toLowerCase().includes(q)));
}

/** A direct subfolder of the area whose name contains a pattern; earlier patterns win. */
export function suggestFolder(items: SourceItem[], areaPath: string, patterns: string[]): SourceItem | null {
  const direct = items.filter((i) => i.isFolder && i.title.startsWith(`${areaPath}/`) && !i.title.slice(areaPath.length + 1).includes('/'));
  for (const p of patterns) {
    const hit = direct.find((i) => i.title.slice(areaPath.length + 1).toLowerCase().includes(p));
    if (hit) return hit;
  }
  return null;
}

/** Digits typed in a time field to "HH:MM" as they come: 18 -> 18, 183 -> 18:3, 830 -> 08:30, 1830 -> 18:30. */
export function formatTimeInput(raw: string): string {
  const d = raw.replace(/\D/g, '').slice(0, 4);
  if (d.length <= 2) return d;
  const split = d.length === 4 || Number(d.slice(0, 2)) <= 23 ? 2 : 1;
  const hours = d.slice(0, split).padStart(2, '0');
  return `${hours}:${d.slice(split)}`;
}

export const isValidTime = (v: string): boolean => /^([01]\d|2[0-3]):[0-5]\d$/.test(v);

/** Adds `step` minutes (negative allowed) to an "HH:MM"; an empty or invalid value starts at 09:00. Wraps around midnight. */
export function shiftTime(v: string, step: number): string {
  const [h, m] = isValidTime(v) ? v.split(':').map(Number) : [9, 0];
  const total = (((h! * 60 + m! + step) % 1440) + 1440) % 1440;
  return `${String(Math.floor(total / 60)).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`;
}
