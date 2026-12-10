// Follows the progress stream of the plan that is running (also after a reload) and reports the final plan.
import { useEffect, useReducer, useRef } from 'react';
import { streamResearch, type ResearchPlan } from '../api';
import { initialRun, reduceRun, type RunState } from '../lib/research';

type Action = { type: 'reset' } | { type: 'event'; event: string; payload: unknown };
const reducer = (s: RunState, a: Action): RunState => (a.type === 'reset' ? initialRun : reduceRun(s, a.event, a.payload));

export function useResearchRun(chatId: string | undefined, plan: ResearchPlan | null, onFinished: (plan: ResearchPlan) => void) {
  const [run, dispatch] = useReducer(reducer, initialRun);
  const finished = useRef(onFinished);
  finished.current = onFinished;
  const planRef = useRef(plan);
  planRef.current = plan;
  const planId = plan?.planId;
  const running = plan?.status === 'running';

  useEffect(() => {
    const base = planRef.current;
    if (!chatId || !base || !planId || !running) return;
    const abort = new AbortController();
    let last: RunState = initialRun;
    dispatch({ type: 'reset' }); // every connection replays from the start
    streamResearch(
      chatId,
      planId,
      (event, payload) => {
        last = reduceRun(last, event, payload);
        dispatch({ type: 'event', event, payload });
      },
      abort.signal,
    )
      .catch(() => undefined)
      .finally(() => {
        if (abort.signal.aborted) return;
        // No verdict (connection lost): the plan stays running and a reload reconnects.
        if (!last.errorCode && !last.report) return;
        const failed = !!last.errorCode;
        finished.current({ ...base, status: failed ? 'failed' : 'done', reportFileId: last.report?.fileId ?? null, errorCode: last.errorCode });
      });
    return () => abort.abort();
  }, [chatId, planId, running]);

  return run;
}
