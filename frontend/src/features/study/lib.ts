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
