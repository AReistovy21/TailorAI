import { useEffect, useRef, useState } from 'react';
import { ChevronDown } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { ErrorLine, Notice } from '@/components/ui/page-kit';
import { listNoteFiles, listSourceFiles, uploadPdf } from '@/features/files/api';
import { createExam, examCreateInputSchema, listExams, type Exam } from '@/features/exams/api';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { timeAgo } from '@/features/tutor/time-ago';
import { extractProgram, getProgram, listSessions, setAreaProgram, logSession, setProgramItem, type Area, type Program, type StudySession } from '../api';
import { AreaStats } from '@/features/stats/components/AreaStats';
import { studyError } from '../errors';
import { EXAM_TYPES, examTypeKinds, examTypeNeedsMould, percentLabel, type ExamType, type SourceItem } from '../lib';
import { PickerDialog } from './PickerDialog';
import { SourcePicker } from './SourcePicker';

/** Side panel of one area: checklist with optimistic ticks, quick actions, its own history. */
export function AreaSheet({ area, onClose, onChanged }: { area: Area; onClose: () => void; onChanged: () => void }) {
  const t = useT();
  const navigate = useNavigate();
  const [program, setProgram] = useState<Program | null>(null);
  const [listOpen, setListOpen] = useState<boolean | null>(null); // null: open only when the list is short
  const [history, setHistory] = useState<StudySession[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [toggleError, setToggleError] = useState(false);
  const [pending, setPending] = useState(false);
  const checklistOpen = listOpen ?? (program?.items.length ?? 0) <= 8;
  const [reload, setReload] = useState(0);
  const [sources, setSources] = useState<SourceItem[]>([]);
  const [areaExams, setAreaExams] = useState<Exam[]>([]);
  const [examType, setExamType] = useState<ExamType>('mixed');
  const [countInput, setCountInput] = useState('8');
  const [material, setMaterial] = useState<string[]>([]);
  const [mould, setMould] = useState<string[]>([]);
  const [genError, setGenError] = useState<string | null>(null);
  const [aiMissing, setAiMissing] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [pickingProgram, setPickingProgram] = useState(false);
  const [settingProgram, setSettingProgram] = useState(false);
  const [programError, setProgramError] = useState<string | null>(null);
  const uploadRef = useRef<HTMLInputElement>(null);
  const titleRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => titleRef.current?.focus(), []);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);
  useEffect(() => {
    let live = true;
    setError(null);
    getProgram(area.folderId).then(
      (p) => live && setProgram(p),
      (e: unknown) => live && setError(studyError(e, t, t.study.loadError)),
    );
    // The area history is the newest sessions filtered here; the page shows the global one.
    listSessions(100).then((r) => live && setHistory(r.items.filter((s) => s.areaFolderId === area.folderId).slice(0, 10)), () => undefined);
    return () => {
      live = false;
    };
  }, [area.folderId, area.programFileId, reload, t]);
  useEffect(() => {
    let live = true;
    listSourceFiles().then((r) => live && setSources(r), () => undefined);
    listExams(50, 0, area.folderId).then((r) => live && setAreaExams(r.items), () => undefined);
    return () => {
      live = false;
    };
  }, [area.folderId]);

  const generate = async () => {
    setGenError(null);
    setAiMissing(false);
    const parsed = examCreateInputSchema.safeParse({
      noteIds: material,
      questionCount: Number.parseInt(countInput, 10) || 0,
      kinds: examTypeKinds(examType),
      areaFolderId: area.folderId,
      styleIds: mould,
    });
    if (!parsed.success) {
      setGenError(material.length === 0 ? t.exams.selectNoteError : t.exams.createError);
      return;
    }
    setGenerating(true);
    try {
      const created = await createExam(parsed.data);
      await logSession(area.folderId, 'exam', typeLabel[examType], created.id).catch(() => undefined);
      onChanged();
      navigate(`/exams/${created.id}`);
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) navigate('/login', { replace: true });
      else if (e instanceof ApiError && e.code === 'ai_not_configured') setAiMissing(true);
      else setGenError(mapDomainErrorMessage(e, t, t.exams.createError));
    } finally {
      setGenerating(false);
    }
  };

  /** Sets the programme file (chosen or uploaded) and builds the checklist from it. */
  const applyProgramFile = async (getId: () => Promise<string>) => {
    setPickingProgram(false);
    setProgramError(null);
    setSettingProgram(true);
    try {
      await setAreaProgram(area.folderId, await getId());
      setProgram(await extractProgram(area.folderId));
      onChanged();
    } catch (e) {
      setProgramError(studyError(e, t, t.study.actionError));
    } finally {
      setSettingProgram(false);
    }
  };

  const toggle = async (index: number, done: boolean) => {
    if (!program || pending) return;
    const before = program;
    setProgram({ ...program, items: program.items.map((i) => (i.index === index ? { ...i, done } : i)) });
    setToggleError(false);
    setPending(true);
    try {
      setProgram(await setProgramItem(area.folderId, index, done));
      onChanged();
    } catch {
      setProgram(before);
      setToggleError(true);
    } finally {
      setPending(false);
    }
  };

  const studyWithTutor = async () => {
    await logSession(area.folderId, 'tutor').catch(() => undefined);
    navigate(`/tutor?area=${encodeURIComponent(area.folderId)}`);
  };

  const typeLabel: Record<ExamType, string> = { choice: t.study.typeChoice, open: t.study.typeOpen, mixed: t.study.typeMixed, simulation: t.study.typeSimulation };
  const needsMould = examTypeNeedsMould(examType) && mould.length === 0;
  const done = program?.items.filter((i) => i.done).length ?? 0;
  const total = program?.items.length ?? 0;
  const percent = total === 0 ? null : Math.round((done / total) * 100);

  return (
    <>
    <div className="fixed inset-0 z-50 flex justify-end bg-background/70" onClick={onClose}>
      <aside
        role="dialog"
        aria-modal="true"
        aria-labelledby="area-sheet-title"
        onClick={(e) => e.stopPropagation()}
        className="flex h-full w-[28rem] max-w-full flex-col gap-4 overflow-y-auto border-l bg-card/95 p-5 shadow-xl backdrop-blur"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h2 id="area-sheet-title" ref={titleRef} tabIndex={-1} className="truncate text-lg font-semibold outline-none">{area.name}</h2>
            <p className="text-xs tabular-nums text-muted-foreground">{percentLabel(percent)} · {done}/{total} {t.study.topics}</p>
          </div>
          <Button variant="ghost" size="sm" onClick={onClose}>{t.study.close}</Button>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button size="sm" onClick={() => void studyWithTutor()}>{t.study.studyWithTutor}</Button>
          <Button asChild size="sm" variant="outline">
            <Link to={`/files?folder=${encodeURIComponent(area.folderId)}`}>{t.study.openFolder}</Link>
          </Button>
        </div>

        <section aria-labelledby="area-checklist" className="space-y-2">
          <h3 id="area-checklist" className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
            <button
              type="button"
              aria-expanded={checklistOpen}
              aria-controls="area-checklist-list"
              onClick={() => setListOpen(!checklistOpen)}
              className="flex w-full items-center justify-between rounded-lg px-1 py-0.5 uppercase tracking-wide hover:bg-accent/50 focus-visible:outline focus-visible:outline-1 focus-visible:outline-ring"
            >
              {t.study.checklist}
              <ChevronDown className={cn('size-4 transition-transform motion-reduce:transition-none', checklistOpen ? 'rotate-180' : '')} aria-hidden="true" />
            </button>
          </h3>
          {error ? (
            <ErrorLine message={error} retryLabel={t.common.retry} onRetry={() => setReload((n) => n + 1)} />
          ) : program === null ? (
            <p role="status" className="text-xs text-muted-foreground">{t.study.pickLoading}</p>
          ) : (
            <>
              {program.needsExtraction ? <Notice role="status">{t.study.needsExtraction}</Notice> : null}
              {toggleError ? <Notice>{t.study.toggleError}</Notice> : null}
              {program.items.length === 0 && !program.needsExtraction ? <p className="text-xs text-muted-foreground">{t.study.checklistEmpty}</p> : null}
              <ul id="area-checklist-list" className={cn('flex-col', checklistOpen ? 'flex' : 'hidden')}>
                {program.items.map((item) => (
                  <li key={item.index}>
                    <label className="flex cursor-pointer items-start gap-2 rounded-lg px-2 py-1.5 text-sm hover:bg-accent/50 has-[:focus-visible]:ring-1 has-[:focus-visible]:ring-ring">
                      <input type="checkbox" checked={item.done} disabled={pending} onChange={(e) => void toggle(item.index, e.target.checked)} className="mt-1 size-4 accent-[var(--lh-success)]" />
                      <span className={item.done ? 'text-muted-foreground line-through' : ''}>{item.text}</span>
                    </label>
                  </li>
                ))}
              </ul>
            </>
          )}
        </section>

        <section aria-label={t.study.programFile} className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant="outline" disabled={settingProgram} onClick={() => setPickingProgram(true)}>{t.study.chooseProgramFile}</Button>
          <Button size="sm" variant="outline" disabled={settingProgram} onClick={() => uploadRef.current?.click()}>{t.study.uploadProgramFile}</Button>
          <input ref={uploadRef} type="file" accept="application/pdf,.pdf" hidden aria-label={t.study.uploadProgramFile} onChange={(e) => {
            const file = e.target.files?.[0];
            e.target.value = '';
            if (file) void applyProgramFile(async () => (await uploadPdf(area.folderId, file)).id);
          }} />
          {settingProgram ? <Notice role="status">{t.study.extracting}</Notice> : null}
          {programError ? <Notice>{programError}</Notice> : null}
        </section>

        <AreaStats areaFolderId={area.folderId} />

        <section aria-labelledby="area-generate" className="space-y-3">
          <h3 id="area-generate" className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{t.study.generateExam}</h3>
          <div role="radiogroup" aria-label={t.study.examType} className="flex flex-wrap gap-2">
            {EXAM_TYPES.map((type) => (
              <button key={type} type="button" role="radio" aria-checked={examType === type} disabled={generating} onClick={() => setExamType(type)} className={cn('rounded-full border px-3 py-1 text-xs focus-visible:outline focus-visible:outline-1 focus-visible:outline-ring', examType === type ? 'border-primary bg-accent' : 'hover:bg-accent/50')}>
                {typeLabel[type]}
              </button>
            ))}
          </div>
          <div className="space-y-1">
            <label htmlFor="area-exam-count" className="block text-xs font-medium uppercase tracking-wide text-muted-foreground">{t.exams.questionCountLabel}</label>
            <input id="area-exam-count" type="number" min={1} max={20} value={countInput} disabled={generating} onChange={(e) => setCountInput(e.target.value)} className="lh-input w-24 rounded-lg border bg-background px-2 py-1 text-sm tabular-nums outline-none focus:ring-1 focus:ring-ring" />
          </div>
          <SourcePicker legend={t.study.materialLabel} items={sources} areaPath={area.path} patterns={['material', 'dispens']} selected={material} onChange={setMaterial} disabled={generating} />
          <SourcePicker legend={t.study.mouldLabel} items={sources} areaPath={area.path} patterns={['prov', 'esam']} selected={mould} onChange={setMould} disabled={generating} />
          {needsMould ? <p className="text-xs text-muted-foreground">{t.study.simulationHint}</p> : null}
          {aiMissing ? (
            <Notice>
              {t.exams.aiNotConfiguredPrefix}{' '}
              <Link to="/settings" className="text-foreground underline underline-offset-2">{t.exams.aiNotConfiguredLink}</Link>
            </Notice>
          ) : null}
          {genError ? <Notice>{genError}</Notice> : null}
          {generating ? <Notice role="status">{t.exams.generatingStatus}</Notice> : null}
          <Button size="sm" disabled={generating || needsMould} onClick={() => void generate()}>{generating ? t.exams.creatingButton : t.study.generateExamButton}</Button>
          <h4 className="pt-1 text-xs font-medium text-muted-foreground">{t.study.areaExams}</h4>
          {areaExams.length === 0 ? (
            <p className="text-xs text-muted-foreground">{t.exams.emptyTitle}</p>
          ) : (
            <ul className="flex flex-col gap-1 text-xs">
              {areaExams.map((x) => (
                <li key={x.id} className="flex justify-between gap-2 px-2">
                  <Link to={`/exams/${x.id}`} className="truncate hover:underline">{x.title}</Link>
                  <span className="tabular-nums text-muted-foreground">{x.score !== null ? `${Math.round(x.score * 100)}%` : '—'}</span>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section aria-labelledby="area-history" className="space-y-2">
          <h3 id="area-history" className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{t.study.areaHistory}</h3>
          {history.length === 0 ? (
            <p className="text-xs text-muted-foreground">{t.study.historyEmpty}</p>
          ) : (
            <ul className="flex flex-col gap-1 text-xs">
              {history.map((s) => (
                <li key={s.id} className="flex justify-between gap-2 px-2">
                  <span>{s.kind === 'tutor' ? t.study.kindTutor : s.kind === 'exam' ? t.study.kindExam : t.study.kindManual}{s.label ? ` · ${s.label}` : ''}</span>
                  <span className="tabular-nums text-muted-foreground">{timeAgo(s.startedAt, t)}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </aside>
    </div>
      {pickingProgram ? (
        <PickerDialog
          tree
          title={t.study.pickProgramTitle}
          emptyText={t.study.pickProgramEmpty}
          load={async () => (await listNoteFiles()).items.map((f) => ({ id: f.id, label: f.title }))}
          onClose={() => setPickingProgram(false)}
          onPick={(id) => void applyProgramFile(async () => id)}
        />
      ) : null}
    </>
  );
}
