// Live state of a research run, built from the progress stream. Pure, so replays are testable.
import { z } from 'zod';
import { reportSchema, type ResearchReport } from '../api';

export const MAX_LINES = 30;
export type StepState = 'pending' | 'running' | 'done' | 'failed';
export interface FeedLine {
  stepIndex: number;
  kind: 'search' | 'open' | 'note';
  text: string;
  url?: string;
}
export interface RunState {
  steps: Record<number, StepState>;
  lines: FeedLine[];
  report: ResearchReport | null;
  errorCode: string | null;
  done: boolean;
}

export const initialRun: RunState = { steps: {}, lines: [], report: null, errorCode: null, done: false };

const stepEvt = z.object({ index: z.number().int(), state: z.enum(['pending', 'running', 'done', 'failed']) });
const searchEvt = z.object({ stepIndex: z.number().int(), query: z.string(), kind: z.enum(['search', 'open']).default('search') });
const sourceEvt = z.object({ stepIndex: z.number().int(), url: z.string(), domain: z.string() });
const noteEvt = z.object({ stepIndex: z.number().int(), title: z.string() });
const errorEvt = z.object({ code: z.string() });

/** Only http(s) URLs become links: javascript:, data: and the like are dropped. */
export function safeUrl(url: string | undefined): string | undefined {
  if (!url) return undefined;
  try {
    const u = new URL(url);
    return u.protocol === 'http:' || u.protocol === 'https:' ? u.href : undefined;
  } catch {
    return undefined;
  }
}

// Green check of a finished step (contrast ok on light and dark cards).
export const DONE_ICON_CLASS = 'size-4 text-emerald-600 dark:text-emerald-400';

// The feed shows only the newest line of a step; older ones stay in state but are not rendered.
export function latestLine(state: RunState, stepIndex: number): FeedLine | undefined {
  return state.lines.filter((l) => l.stepIndex === stepIndex).pop();
}

function addLine(state: RunState, line: FeedLine): RunState {
  // A replayed event must not add its line twice.
  if (state.lines.some((l) => l.stepIndex === line.stepIndex && l.kind === line.kind && l.text === line.text)) return state;
  return { ...state, lines: [...state.lines, line].slice(-MAX_LINES) };
}

export function reduceRun(state: RunState, event: string, payload: unknown): RunState {
  if (event === 'research_step') {
    const p = stepEvt.safeParse(payload);
    return p.success ? { ...state, steps: { ...state.steps, [p.data.index]: p.data.state } } : state;
  }
  if (event === 'research_search') {
    const p = searchEvt.safeParse(payload);
    return p.success ? addLine(state, { stepIndex: p.data.stepIndex, kind: p.data.kind, text: p.data.query }) : state;
  }
  if (event === 'research_source') {
    const p = sourceEvt.safeParse(payload);
    return p.success ? addLine(state, { stepIndex: p.data.stepIndex, kind: 'open', text: p.data.domain, url: safeUrl(p.data.url) }) : state;
  }
  if (event === 'research_note') {
    const p = noteEvt.safeParse(payload);
    return p.success ? addLine(state, { stepIndex: p.data.stepIndex, kind: 'note', text: p.data.title }) : state;
  }
  if (event === 'research_report') {
    const p = reportSchema.safeParse(payload);
    return p.success ? { ...state, report: p.data } : state;
  }
  if (event === 'research_error') {
    const p = errorEvt.safeParse(payload);
    return p.success ? { ...state, errorCode: p.data.code } : state;
  }
  if (event === 'done') return { ...state, done: true };
  return state;
}
