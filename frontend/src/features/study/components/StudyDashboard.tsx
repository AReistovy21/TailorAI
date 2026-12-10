import { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bot, ClipboardCheck, MoreHorizontal, NotebookPen, Plus } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { ConfirmDeleteDialog, EmptyState, ErrorLine, Notice } from '@/components/ui/page-kit';
import { StatusBadge } from '@/components/ui/status-badge';
import { listFolderFiles, listNoteFiles } from '@/features/files/api';
import { timeAgo } from '@/features/tutor/time-ago';
import { getLocale, useLanguage, useT } from '@/lib/i18n';
import { useLabQuery } from '@/lib/useLabQuery';
import { cn } from '@/lib/utils';
import { getStudyStats, type AreaStat } from '@/features/stats/api';
import { AreaTrail } from '@/features/stats/components/AreaTrail';
import { FocusBlock } from '@/features/stats/components/FocusBlock';
import { createArea, extractProgram, listAreas, listSessions, removeArea, setAreaProgram, type Area, type StudySession } from '../api';
import { studyError } from '../errors';
import { areaColor, percentLabel } from '../lib';
import { AreaDonut } from './AreaDonut';
import { AreaSheet } from './AreaSheet';
import { PickerDialog } from './PickerDialog';
import { StudyCalendar } from './StudyCalendar';

const KIND_ICON = { tutor: Bot, exam: ClipboardCheck, manual: NotebookPen } as const;

function AreaCard({ area, stat, index, busy, onOpen, onChangeProgram, onExtract, onRemove }: { area: Area; stat: AreaStat | undefined; index: number; busy: boolean; onOpen: () => void; onChangeProgram: () => void; onExtract: () => void; onRemove: () => void }) {
  const t = useT();
  const { language } = useLanguage();
  const [menu, setMenu] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!menu) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === 'Escape' : !menuRef.current?.contains(e.target as Node)) setMenu(false);
    };
    window.addEventListener('mousedown', close);
    window.addEventListener('keydown', close);
    return () => {
      window.removeEventListener('mousedown', close);
      window.removeEventListener('keydown', close);
    };
  }, [menu]);
  const act = (fn: () => void) => () => {
    setMenu(false);
    fn();
  };
  const next = area.nextExam
    ? new Intl.DateTimeFormat(getLocale(language), { day: 'numeric', month: 'short' }).format(new Date(`${area.nextExam.date}T00:00:00`))
    : null;

  return (
    <li className="relative border-b border-r bg-card/60 p-5 backdrop-blur transition-colors focus-within:bg-card/80 hover:bg-card/80">
      <div className="flex flex-col gap-4 lg:flex-row lg:gap-5">
      <button type="button" onClick={onOpen} aria-label={`${t.study.openArea}: ${area.name}`} className="flex w-full items-center justify-between gap-5 text-left lg:w-[22rem] lg:shrink-0 focus-visible:outline focus-visible:outline-1 focus-visible:outline-ring">
        <span className="min-w-0 flex-1 space-y-2">
          <span className="block truncate text-xl font-semibold">{area.name}</span>
          {area.percent !== null ? <span className="block text-xs tabular-nums text-muted-foreground">{area.topicsDone}/{area.topicsTotal} {t.study.topics}</span> : null}
          {next ? <StatusBadge text={`${t.study.nextExam}: ${next}`} color={areaColor(index)} /> : null}
          <span className="block text-xs text-muted-foreground">
            {t.study.lastStudied}: {area.lastStudiedAt ? timeAgo(area.lastStudiedAt, t) : t.study.neverStudied} · <span className="tabular-nums">{area.sessions7d}</span> {t.study.sessions7d}
          </span>
        <AreaDonut
          percent={area.percent}
          color={areaColor(index)}
          emptyText={t.study.addProgram}
          ariaLabel={area.percent === null ? t.study.addProgram : `${percentLabel(area.percent)} ${t.study.programDone}`}
        />
        </span>
      </button>
      <AreaTrail stat={stat} />
      </div>

      <div ref={menuRef} className="absolute right-3 top-3">
        <button
          type="button"
          aria-label={`${t.study.areaMenu}: ${area.name}`}
          aria-haspopup="menu"
          aria-expanded={menu}
          disabled={busy}
          onClick={() => setMenu((v) => !v)}
          className="rounded-lg p-1.5 text-muted-foreground hover:bg-accent hover:text-foreground focus-visible:outline focus-visible:outline-1 focus-visible:outline-ring disabled:opacity-50"
        >
          <MoreHorizontal aria-hidden className="size-4" />
        </button>
        {menu ? (
          <div role="menu" className="absolute right-0 z-10 mt-1 w-48 rounded-xl border bg-card p-1 text-sm shadow-xl">
            {[
              [t.study.changeProgram, onChangeProgram],
              [t.study.extractChecklist, onExtract],
              [t.study.removeArea, onRemove],
            ].map(([label, fn]) => (
              <button key={label as string} type="button" role="menuitem" onClick={act(fn as () => void)} className="block w-full rounded-lg px-3 py-1.5 text-left hover:bg-accent focus-visible:bg-accent focus-visible:outline-none">
                {label as string}
              </button>
            ))}
          </div>
        ) : null}
      </div>
    </li>
  );
}

/** Areas with progress, the calendar and the last 30 study sessions; exams are generated from the side panel of an area. */
export function StudyDashboard() {
  const t = useT();
  const areasQuery = useLabQuery(useCallback(() => listAreas(), []), t.errors.forbidden, t.study.loadError);
  const sessionsQuery = useLabQuery(useCallback(() => listSessions(30), []), t.errors.forbidden, t.study.loadError);
  const statsQuery = useLabQuery(useCallback(() => getStudyStats(), []), t.errors.forbidden, t.stats.loadError);
  const areas = areasQuery.data ?? [];
  const statOf = (id: string) => statsQuery.data?.areas.find((a) => a.areaFolderId === id);

  const [picker, setPicker] = useState<'area' | { program: Area } | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [removing, setRemoving] = useState<Area | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [removeError, setRemoveError] = useState<string | null>(null);

  const refresh = () => {
    void areasQuery.refresh();
    void sessionsQuery.refresh();
    void statsQuery.refresh();
  };
  const run = async (folderId: string | null, action: () => Promise<unknown>) => {
    setMessage(null);
    setBusyId(folderId);
    try {
      await action();
      refresh();
    } catch (e) {
      setMessage(studyError(e, t, t.study.actionError));
    } finally {
      setBusyId(null);
    }
  };

  const openArea = areas.find((a) => a.folderId === openId) ?? null;
  const sessions: StudySession[] = sessionsQuery.data?.items ?? [];

  return (
    <div className="space-y-8">
      <section aria-labelledby="areas-heading" className="space-y-3">
        <div className="flex items-center justify-between gap-3">
          <h2 id="areas-heading" className="text-sm uppercase tracking-widest text-foreground">{t.study.areasHeading}</h2>
          <Button size="sm" onClick={() => setPicker('area')}><Plus aria-hidden /> {t.study.addArea}</Button>
        </div>
        {message ? <Notice>{message}</Notice> : null}
        {areasQuery.status === 'error' ? (
          <ErrorLine message={areasQuery.errorMessage ?? ''} retryLabel={t.common.retry} onRetry={() => void areasQuery.refresh()} />
        ) : areasQuery.data === null ? (
          <p role="status" className="text-xs text-muted-foreground/70">{t.study.pickLoading}</p>
        ) : areas.length === 0 ? (
          <EmptyState title={t.study.noAreasTitle} description={t.study.noAreasDescription} />
        ) : (
          <div className="overflow-hidden rounded-2xl border"><ul className="-mb-px -mr-px grid grid-cols-1 gap-0">
            {areas.map((area, i) => (
              <AreaCard
                key={area.folderId}
                area={area}
                stat={statOf(area.folderId)}
                index={i}
                busy={busyId === area.folderId}
                onOpen={() => setOpenId(area.folderId)}
                onChangeProgram={() => setPicker({ program: area })}
                onExtract={() => void run(area.folderId, () => extractProgram(area.folderId))}
                onRemove={() => setRemoving(area)}
              />
            ))}
          </ul></div>
        )}
        {busyId ? <Notice role="status">{t.study.extracting}</Notice> : null}
      </section>

      <FocusBlock q={statsQuery} />

      <StudyCalendar areas={areas} onChanged={() => void areasQuery.refresh()} />

      <section aria-labelledby="history-heading" className="space-y-2">
        <h2 id="history-heading" className="text-sm uppercase tracking-widest text-foreground">{t.study.historyHeading}</h2>
        {sessions.length === 0 ? (
          <p className="text-xs text-muted-foreground">{t.study.historyEmpty}</p>
        ) : (
          <ul className="flex flex-col gap-1">
            {sessions.map((s) => {
              const Icon = KIND_ICON[s.kind];
              return (
                <li key={s.id} className="flex items-center gap-3 rounded-lg px-3 py-1.5 text-sm hover:bg-accent/50">
                  <Icon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
                  <span className="sr-only">{s.kind === 'tutor' ? t.study.kindTutor : s.kind === 'exam' ? t.study.kindExam : t.study.kindManual}</span>
                  <Link to={`/files?folder=${encodeURIComponent(s.areaFolderId)}`} className="font-medium hover:underline">{s.areaName}</Link>
                  {s.label ? <span className="min-w-0 flex-1 truncate text-muted-foreground">{s.label}</span> : <span className="flex-1" />}
                  <span className={cn('text-xs tabular-nums text-muted-foreground')}>{timeAgo(s.startedAt, t)}</span>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      {picker === 'area' ? (
        <PickerDialog
          title={t.study.pickFolderTitle}
          emptyText={t.study.pickFolderEmpty}
          load={async () => (await listFolderFiles()).map((f) => ({ id: f.id, label: f.title }))}
          onClose={() => setPicker(null)}
          onPick={(id) => {
            setPicker(null);
            void run(null, () => createArea(id));
          }}
        />
      ) : picker ? (
        <PickerDialog
          title={t.study.pickProgramTitle}
          emptyText={t.study.pickProgramEmpty}
          tree
          load={async () => (await listNoteFiles()).items.map((f) => ({ id: f.id, label: f.title }))}
          onClose={() => setPicker(null)}
          onPick={(id) => {
            const { program: area } = picker;
            setPicker(null);
            void run(area.folderId, () => setAreaProgram(area.folderId, id));
          }}
        />
      ) : null}

      {removing ? (
        <ConfirmDeleteDialog
          title={`${t.study.removeArea}: ${removing.name}`}
          body={t.study.removeAreaBody}
          confirmLabel={t.study.confirmRemove}
          cancelLabel={t.common.cancel}
          busy={busyId === removing.folderId}
          failure={removeError}
          onConfirm={() => {
            setRemoveError(null);
            setBusyId(removing.folderId);
            removeArea(removing.folderId).then(
              () => {
                setRemoving(null);
                setBusyId(null);
                refresh();
              },
              (e: unknown) => {
                setRemoveError(studyError(e, t, t.study.actionError));
                setBusyId(null);
              },
            );
          }}
          onClose={() => {
            setRemoving(null);
            setRemoveError(null);
          }}
        />
      ) : null}

      {openArea ? (
        <AreaSheet
          area={openArea}
          onClose={() => setOpenId(null)}
          onChanged={refresh}
        />
      ) : null}
    </div>
  );
}
