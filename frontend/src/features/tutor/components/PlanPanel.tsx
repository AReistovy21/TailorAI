// The Deep Research plan in the transcript: read-only card, an edit form while it is a draft, and the approved state.
import { useEffect, useRef, useState } from 'react';
import { ArrowDown, ArrowUp, Plus, Trash2, X } from 'lucide-react';
import { z } from 'zod';
import { mapDomainErrorMessage, mapErrorCodeMessage, useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { approvePlan, cancelResearch, startResearch, updatePlan, type ModelChoice, type ResearchPlan } from '../api';
import { NO_WEB_PROVIDERS } from '../hooks/useChatMode';
import type { RunState } from '../lib/research';
import { ResearchProgress } from './ResearchProgress';

const MAX_STEPS = 8;

const editSchema = z.object({
  title: z.string().trim().min(1).max(120),
  goal: z.string().trim().min(1).max(500),
  steps: z.array(z.object({ question: z.string().trim().min(3).max(300) })).min(1).max(MAX_STEPS),
});

const FIELD = 'w-full rounded-md border bg-background px-2 py-1.5 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring';
const BTN = 'rounded-md border px-3 py-1.5 text-xs hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50';
const ICON_BTN = 'rounded p-1 hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-40';

interface PlanPanelProps {
  chatId: string;
  plan: ResearchPlan;
  onChange: (plan: ResearchPlan) => void;
  model: ModelChoice | null;
  runState: RunState;
  onClose: () => void;
}

export function PlanPanel({ chatId, plan, onChange, model, runState, onClose }: PlanPanelProps) {
  const t = useT();
  const panelRef = useRef<HTMLElement>(null);
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState('');
  const [goal, setGoal] = useState('');
  const [steps, setSteps] = useState<string[]>([]);
  const [errors, setErrors] = useState<{ title?: string; goal?: string; steps?: string; questions?: string }>({});
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const titleRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null; // the chip that opened the panel
    panelRef.current?.focus();
    return () => opener?.focus();
  }, []);

  useEffect(() => {
    if (editing) titleRef.current?.focus();
  }, [editing]);

  const draft = plan.status === 'draft';
  const label = (template: string, n: number) => template.replace('{n}', String(n));

  const startEdit = () => {
    setTitle(plan.title);
    setGoal(plan.goal);
    setSteps(plan.steps.map((s) => s.question));
    setErrors({});
    setActionError(null);
    setEditing(true);
  };

  const move = (i: number, d: -1 | 1) =>
    setSteps((cur) => {
      const next = [...cur];
      [next[i], next[i + d]] = [next[i + d], next[i]];
      return next;
    });

  const run = async (call: () => Promise<ResearchPlan>): Promise<boolean> => {
    setBusy(true);
    setActionError(null);
    try {
      onChange(await call());
      return true;
    } catch (error) {
      setActionError(mapDomainErrorMessage(error, t, t.tutor.planActionError));
      return false;
    } finally {
      setBusy(false);
    }
  };

  const save = async () => {
    const body = { title, goal, steps: steps.map((question) => ({ question })) };
    const parsed = editSchema.safeParse(body);
    if (!parsed.success) {
      const paths = new Set(parsed.error.issues.map((i) => i.path.join('.')));
      setErrors({
        title: paths.has('title') ? t.tutor.planErrTitle : undefined,
        goal: paths.has('goal') ? t.tutor.planErrGoal : undefined,
        steps: paths.has('steps') ? t.tutor.planErrSteps : undefined,
        questions: [...paths].some((p) => p.startsWith('steps.')) ? t.tutor.planErrQuestion : undefined,
      });
      return;
    }
    setErrors({});
    if (await run(() => updatePlan(chatId, plan.planId, parsed.data))) setEditing(false);
  };

  const status = t.tutor.planStatus[plan.status];
  const noWeb = !model || NO_WEB_PROVIDERS.includes(model.provider);
  const start = () => model && void run(() => startResearch(chatId, plan.planId, model));

  return (
    <aside
      ref={panelRef}
      role="dialog"
      aria-label={t.tutor.planLabel}
      tabIndex={-1}
      onKeyDown={(e) => {
        if (e.key === 'Escape') onClose();
      }}
      className="fixed inset-0 z-40 overflow-y-auto bg-background p-4 text-sm focus:outline-none md:static md:inset-auto md:z-auto md:w-[26rem] md:shrink-0 md:border-l"
    >
      <div className="mb-2 flex items-center justify-between gap-2">
        <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{t.tutor.planLabel}</span>
        <span aria-live="polite" data-testid="plan-status" className={cn('rounded-full px-2 py-0.5 text-xs', draft ? 'bg-muted' : 'bg-accent')}>
          {status}
        </span>
        <button type="button" aria-label={t.tutor.planClose} onClick={onClose} className={ICON_BTN}>
          <X className="size-4" aria-hidden="true" />
        </button>
      </div>

      {editing ? (
        <form
          noValidate
          onSubmit={(e) => {
            e.preventDefault();
            void save();
          }}
          className="flex flex-col gap-3"
        >
          <label className="flex flex-col gap-1">
            <span className="text-xs text-muted-foreground">{t.tutor.planTitleField}</span>
            <input ref={titleRef} value={title} onChange={(e) => setTitle(e.target.value)} aria-invalid={!!errors.title} className={FIELD} />
            {errors.title ? <span role="alert" className="text-xs text-destructive">{errors.title}</span> : null}
          </label>
          <label className="flex flex-col gap-1">
            <span className="text-xs text-muted-foreground">{t.tutor.planGoalField}</span>
            <textarea value={goal} onChange={(e) => setGoal(e.target.value)} rows={3} aria-invalid={!!errors.goal} className={FIELD} />
            {errors.goal ? <span role="alert" className="text-xs text-destructive">{errors.goal}</span> : null}
          </label>
          <fieldset className="flex flex-col gap-2">
            <legend className="mb-1 text-xs text-muted-foreground">{t.tutor.planSteps}</legend>
            {steps.map((q, i) => (
              <div key={i} className="flex items-start gap-1">
                <textarea
                  aria-label={label(t.tutor.planStepField, i + 1)}
                  value={q}
                  rows={2}
                  onChange={(e) => setSteps((cur) => cur.map((v, j) => (j === i ? e.target.value : v)))}
                  className={FIELD}
                />
                <button type="button" aria-label={label(t.tutor.planMoveUp, i + 1)} disabled={i === 0} onClick={() => move(i, -1)} className={ICON_BTN}>
                  <ArrowUp className="size-4" aria-hidden="true" />
                </button>
                <button type="button" aria-label={label(t.tutor.planMoveDown, i + 1)} disabled={i === steps.length - 1} onClick={() => move(i, 1)} className={ICON_BTN}>
                  <ArrowDown className="size-4" aria-hidden="true" />
                </button>
                <button type="button" aria-label={label(t.tutor.planRemoveStep, i + 1)} onClick={() => setSteps((cur) => cur.filter((_, j) => j !== i))} className={ICON_BTN}>
                  <Trash2 className="size-4" aria-hidden="true" />
                </button>
              </div>
            ))}
            {errors.steps ? <span role="alert" className="text-xs text-destructive">{errors.steps}</span> : null}
            {errors.questions ? <span role="alert" className="text-xs text-destructive">{errors.questions}</span> : null}
            <button type="button" disabled={steps.length >= MAX_STEPS} onClick={() => setSteps((cur) => [...cur, ''])} className={cn(BTN, 'flex w-fit items-center gap-1')}>
              <Plus className="size-3.5" aria-hidden="true" />
              {t.tutor.planAddStep}
            </button>
          </fieldset>
          {actionError ? <p role="alert" className="text-xs text-destructive">{actionError}</p> : null}
          <div className="flex gap-2">
            <button type="submit" disabled={busy} className={BTN}>{t.tutor.planSave}</button>
            <button type="button" disabled={busy} onClick={() => setEditing(false)} className={BTN}>{t.tutor.planCancel}</button>
          </div>
        </form>
      ) : (
        <>
          <h3 className="mb-1 font-medium">{plan.title}</h3>
          <p className="mb-3 text-muted-foreground">
            <span className="font-medium">{t.tutor.planGoal}: </span>
            {plan.goal}
          </p>
          {plan.status !== 'running' ? (
            <ol className="mb-3 list-decimal space-y-1 pl-5">
              {plan.steps.map((s) => (
                <li key={s.id}>{s.question}</li>
              ))}
            </ol>
          ) : null}
          {actionError ? <p role="alert" className="mb-2 text-xs text-destructive">{actionError}</p> : null}
          {draft ? (
            <div className="flex gap-2">
              <button type="button" disabled={busy} onClick={startEdit} className={BTN}>{t.tutor.planEdit}</button>
              <button type="button" disabled={busy} onClick={() => void run(() => approvePlan(chatId, plan.planId))} className={cn(BTN, 'bg-accent')}>
                {t.tutor.planApprove}
              </button>
            </div>
          ) : null}
          {plan.status === 'approved' || plan.status === 'failed' || plan.status === 'cancelled' ? (
            <div className="mt-2 flex flex-col items-start gap-1">
              {plan.status !== 'approved' ? (
                <p role="alert" className="text-xs text-destructive">
                  {plan.status === 'cancelled' ? t.tutor.researchCancelled : mapErrorCodeMessage(plan.errorCode, t, t.tutor.researchFailed)}
                </p>
              ) : null}
              <button type="button" disabled={busy || noWeb} aria-describedby={noWeb ? 'research-noweb' : undefined} onClick={start} className={cn(BTN, 'bg-primary text-primary-foreground hover:bg-primary/90')}>
                {plan.status === 'approved' ? t.tutor.researchStart : t.tutor.researchRetry}
              </button>
              {noWeb ? <p id="research-noweb" className="text-xs text-muted-foreground">{t.tutor.researchNoWeb}</p> : null}
            </div>
          ) : null}
          {plan.status === 'running' ? (
            <ResearchProgress
              plan={plan}
              run={runState}
              cancelling={busy}
              onCancel={() => void run(() => cancelResearch(chatId, plan.planId))}
            />
          ) : null}
        </>
      )}
    </aside>
  );
}
