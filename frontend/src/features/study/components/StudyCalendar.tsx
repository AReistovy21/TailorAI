import { useCallback, useMemo, useState, type FormEvent } from 'react';
import { ChevronLeft, ChevronRight, Plus } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { ErrorLine, Notice } from '@/components/ui/page-kit';
import { getLocale, useLanguage, useT } from '@/lib/i18n';
import { useLabQuery } from '@/lib/useLabQuery';
import { cn } from '@/lib/utils';
import { createEvent, deleteEvent, eventInputSchema, listEvents, updateEvent, type Area, type StudyEvent } from '../api';
import { TimeField } from './TimeField';
import { studyError } from '../errors';
import { areaColor, buildMonthGrid, groupEventsByDay, isoDate, isValidTime, shiftMonth } from '../lib';

const fieldClass = 'lh-input w-full rounded-lg border bg-background px-2 py-1.5 text-foreground outline-none focus:ring-1 focus:ring-ring';

function EventDialog({ areas, event, date, onClose, onSaved }: { areas: Area[]; event: StudyEvent | null; date: string; onClose: () => void; onSaved: () => void }) {
  const t = useT();
  const [title, setTitle] = useState(event?.title ?? '');
  const [day, setDay] = useState(event?.date ?? date);
  const [time, setTime] = useState(event?.time ?? '');
  const [area, setArea] = useState(event?.areaFolderId ?? '');
  const [note, setNote] = useState(event?.note ?? '');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const run = async (action: () => Promise<unknown>) => {
    setBusy(true);
    try {
      await action();
      onSaved();
    } catch (e) {
      setError(studyError(e, t, t.study.actionError));
      setBusy(false);
    }
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (time && !isValidTime(time)) return setError(t.study.eventTimeInvalid);
    const parsed = eventInputSchema.safeParse({ title, date: day, time: time || null, areaFolderId: area || null, note: note.trim() || null });
    if (!parsed.success) return setError(t.study.eventSaveError);
    void run(() => (event ? updateEvent(event.id, parsed.data) : createEvent(parsed.data)));
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-background/80" onClick={() => !busy && onClose()} onKeyDown={(e) => e.key === 'Escape' && !busy && onClose()}>
      <form role="dialog" aria-modal="true" aria-labelledby="event-title" onSubmit={submit} onClick={(e) => e.stopPropagation()} className="w-[26rem] max-w-[calc(100vw-2rem)] space-y-3 rounded-xl border bg-card p-5 shadow-xl">
        <h2 id="event-title" className="text-sm font-semibold">{event ? t.study.editEvent : t.study.newEvent}</h2>
        <label className="block space-y-1 text-xs text-muted-foreground">
          {t.study.eventTitle}
          <input autoFocus required maxLength={120} value={title} onChange={(e) => setTitle(e.target.value)} className={fieldClass} />
        </label>
        <div className="grid grid-cols-2 gap-3">
          <label className="block space-y-1 text-xs text-muted-foreground">
            {t.study.eventDate}
            <input type="date" required value={day} onChange={(e) => setDay(e.target.value)} className={fieldClass} />
          </label>
          <label className="block space-y-1 text-xs text-muted-foreground">
            {t.study.eventTime}
            <TimeField value={time} onChange={setTime} className={fieldClass} />
          </label>
        </div>
        <label className="block space-y-1 text-xs text-muted-foreground">
          {t.study.eventArea}
          <select value={area} onChange={(e) => setArea(e.target.value)} className={fieldClass}>
            <option value="">{t.study.eventNoArea}</option>
            {areas.map((a) => (
              <option key={a.folderId} value={a.folderId}>{a.name}</option>
            ))}
          </select>
        </label>
        <label className="block space-y-1 text-xs text-muted-foreground">
          {t.study.eventNote}
          <textarea maxLength={500} rows={2} value={note} onChange={(e) => setNote(e.target.value)} className={fieldClass} />
        </label>
        {error ? <Notice>{error}</Notice> : null}
        <div className="flex justify-between gap-2">
          {event ? (
            <Button type="button" variant="ghost" size="sm" disabled={busy} onClick={() => void run(() => deleteEvent(event.id))}>{t.study.eventDelete}</Button>
          ) : <span />}
          <div className="flex gap-2">
            <Button type="button" variant="ghost" size="sm" disabled={busy} onClick={onClose}>{t.common.cancel}</Button>
            <Button type="submit" size="sm" disabled={busy}>{t.study.eventSave}</Button>
          </div>
        </div>
      </form>
    </div>
  );
}

/** Month grid (Monday first) plus the next five exams; events are coloured by area. */
export function StudyCalendar({ areas, onChanged }: { areas: Area[]; onChanged: () => void }) {
  const t = useT();
  const { language } = useLanguage();
  const locale = getLocale(language);
  const today = isoDate(new Date());
  const [cursor, setCursor] = useState(() => ({ year: new Date().getFullYear(), month: new Date().getMonth() }));
  const [dialog, setDialog] = useState<{ event: StudyEvent | null; date: string } | null>(null);

  const weeks = useMemo(() => buildMonthGrid(cursor.year, cursor.month), [cursor]);
  const from = weeks[0]![0]!.date;
  const to = weeks[weeks.length - 1]![6]!.date;
  const month = useQuery(useCallback(() => listEvents(from, to), [from, to]), t);
  const upcoming = useQuery(
    useCallback(() => {
      const end = new Date();
      end.setFullYear(end.getFullYear() + 1);
      return listEvents(today, isoDate(end));
    }, [today]),
    t,
  );
  const byDay = useMemo(() => groupEventsByDay(month.data ?? []), [month.data]);
  const next5 = (upcoming.data ?? []).slice().sort((a, b) => `${a.date} ${a.time ?? ''}`.localeCompare(`${b.date} ${b.time ?? ''}`)).slice(0, 5);

  const colorOf = (folderId: string | null) => (folderId ? areaColor(areas.findIndex((a) => a.folderId === folderId)) : 'var(--lh-accent)');
  const dayFmt = new Intl.DateTimeFormat(locale, { dateStyle: 'full' });
  const label = (iso: string) => dayFmt.format(new Date(`${iso}T00:00:00`));
  const weekdays = Array.from({ length: 7 }, (_, i) => new Intl.DateTimeFormat(locale, { weekday: 'short' }).format(new Date(2024, 0, 1 + i)));
  const monthTitle = new Intl.DateTimeFormat(locale, { month: 'long', year: 'numeric' }).format(new Date(cursor.year, cursor.month, 1));
  const refresh = () => {
    void month.refresh();
    void upcoming.refresh();
    onChanged();
  };

  return (
    <section aria-labelledby="calendar-heading" className="grid gap-4 lg:grid-cols-[1fr_16rem]">
      <div className="space-y-3 rounded-2xl border bg-card/60 p-4 backdrop-blur">
        <div className="flex items-center justify-between gap-2">
          <h2 id="calendar-heading" className="text-sm font-semibold capitalize">{monthTitle}</h2>
          <div className="flex items-center gap-1">
            <Button variant="ghost" size="sm" aria-label={t.study.prevMonth} onClick={() => setCursor((c) => shiftMonth(c.year, c.month, -1))}><ChevronLeft aria-hidden /></Button>
            <Button variant="ghost" size="sm" onClick={() => setCursor({ year: new Date().getFullYear(), month: new Date().getMonth() })}>{t.study.today}</Button>
            <Button variant="ghost" size="sm" aria-label={t.study.nextMonth} onClick={() => setCursor((c) => shiftMonth(c.year, c.month, 1))}><ChevronRight aria-hidden /></Button>
            <Button size="sm" onClick={() => setDialog({ event: null, date: today })}><Plus aria-hidden /> {t.study.addEvent}</Button>
          </div>
        </div>
        {month.status === 'error' ? <ErrorLine message={month.errorMessage ?? ''} retryLabel={t.common.retry} onRetry={() => void month.refresh()} /> : null}
        <div role="grid" aria-labelledby="calendar-heading" aria-busy={month.status === 'loading'} className="text-xs">
          <div role="row" className="grid grid-cols-7">
            {weekdays.map((w) => (
              <div key={w} role="columnheader" className="px-1 pb-1 text-center uppercase tracking-wide text-muted-foreground">{w}</div>
            ))}
          </div>
          {weeks.map((week) => (
            <div key={week[0]!.date} role="row" className="grid grid-cols-7">
              {week.map((cell) => (
                <div key={cell.date} role="gridcell" aria-current={cell.date === today ? 'date' : undefined} className={cn('group min-h-20 border-t p-1', !cell.inMonth && 'opacity-40')}>
                  <button
                    type="button"
                    aria-label={`${t.study.addEventOn} ${label(cell.date)}`}
                    onClick={() => setDialog({ event: null, date: cell.date })}
                    className={cn('flex size-6 items-center justify-center rounded-full tabular-nums hover:bg-accent focus-visible:outline focus-visible:outline-1 focus-visible:outline-ring', cell.date === today && 'bg-primary text-primary-foreground hover:bg-primary')}
                  >
                    {cell.day}
                  </button>
                  <ul className="mt-1 space-y-0.5">
                    {(byDay[cell.date] ?? []).map((ev) => (
                      <li key={ev.id}>
                        <button
                          type="button"
                          onClick={() => setDialog({ event: ev, date: ev.date })}
                          className="flex w-full items-center gap-1 truncate rounded px-1 py-0.5 text-left hover:bg-accent focus-visible:outline focus-visible:outline-1 focus-visible:outline-ring"
                        >
                          <span aria-hidden className="size-2 shrink-0 rounded-full" style={{ background: colorOf(ev.areaFolderId) }} />
                          <span className="truncate">{ev.time ? `${ev.time} ` : ''}{ev.title}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          ))}
        </div>
      </div>

      <aside aria-labelledby="upcoming-heading" className="space-y-2 rounded-2xl border bg-card/60 p-4 backdrop-blur">
        <h3 id="upcoming-heading" className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{t.study.upcomingHeading}</h3>
        {next5.length === 0 ? (
          <p className="text-xs text-muted-foreground">{t.study.upcomingEmpty}</p>
        ) : (
          <ul className="space-y-1">
            {next5.map((ev) => (
              <li key={ev.id}>
                <button type="button" onClick={() => setDialog({ event: ev, date: ev.date })} className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-sm hover:bg-accent/50">
                  <span aria-hidden className="size-2 shrink-0 rounded-full" style={{ background: colorOf(ev.areaFolderId) }} />
                  <span className="min-w-0 flex-1 truncate">{ev.title}</span>
                  <span className="text-xs tabular-nums text-muted-foreground">{new Intl.DateTimeFormat(locale, { day: 'numeric', month: 'short' }).format(new Date(`${ev.date}T00:00:00`))}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </aside>

      {dialog ? (
        <EventDialog
          areas={areas}
          event={dialog.event}
          date={dialog.date}
          onClose={() => setDialog(null)}
          onSaved={() => {
            setDialog(null);
            refresh();
          }}
        />
      ) : null}
    </section>
  );
}

function useQuery<T>(fetcher: () => Promise<T>, t: ReturnType<typeof useT>) {
  return useLabQuery(fetcher, t.errors.forbidden, t.study.loadError);
}
