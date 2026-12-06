import { useCallback, useEffect, useState } from 'react';
import { useT } from '@/lib/i18n';
import { cancelRun, listRuns, resumeRun, runStreamUrl, startRun } from '../api';
import { answered, applyEvent, applyRun, initialRunView, type RunView } from '../runEvents';
import { runEventSchema, type Run, type RunEvent, type Workflow } from '../schemas';

const LIVE = new Set(['queued', 'running', 'waiting_input']);
const EVENT_TYPES = ['run.started', 'node.started', 'node.step', 'node.log', 'node.completed', 'node.error', 'approval.required', 'run.finished'];

function parseEvent(raw: unknown): RunEvent | null {
  if (typeof raw !== 'string') return null;
  try {
    const parsed = runEventSchema.safeParse(JSON.parse(raw));
    return parsed.success ? parsed.data : null;
  } catch {
    return null; // a malformed event is dropped, the stream goes on
  }
}

export function useWorkflowRun(projectId: string, workflow: Workflow | null, save: () => Promise<Workflow | null>, dirty: boolean) {
  const t = useT();
  const [runId, setRunId] = useState<string | null>(null);
  const [view, setView] = useState<RunView>(initialRunView);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const workflowId = workflow?.id ?? null;
  const live = view.status !== null && LIVE.has(view.status);

  const adopt = useCallback((run: Run) => {
    setRunId(run.id);
    setView((v) => applyRun(v, run));
  }, []);

  // Pick up the live run, or else the last one, after a page reload: the stream replays its events.
  useEffect(() => {
    if (!workflowId) return undefined;
    let cancelled = false;
    listRuns(projectId, workflowId)
      .then((runs) => {
        const current = runs.find((r) => LIVE.has(r.status)) ?? runs[0];
        if (!cancelled && current) adopt(current);
      })
      .catch(() => {
        if (!cancelled) setError(t.studio.workspace.runError);
      });
    return () => {
      cancelled = true;
    };
  }, [projectId, workflowId, adopt, t.studio.workspace.runError]);

  useEffect(() => {
    if (!runId) return undefined;
    // Opened even for a finished run: the server replays its stored events, then ends the stream.
    const source = new EventSource(runStreamUrl(projectId, runId));
    for (const type of EVENT_TYPES) {
      source.addEventListener(type, (message) => {
        const event = parseEvent((message as MessageEvent).data);
        if (!event) return;
        setView((v) => applyEvent(v, event));
        if (type === 'run.finished') source.close(); // else EventSource reconnects and replays forever
      });
    }
    return () => source.close();
  }, [projectId, runId]);

  const act = useCallback(
    async (action: () => Promise<Run>, message: string, before?: () => void) => {
      setBusy(true);
      setError(null);
      try {
        const run = await action();
        before?.();
        adopt(run);
      } catch {
        setError(message);
      } finally {
        setBusy(false);
      }
    },
    [adopt],
  );

  const start = useCallback(async () => {
    const saved = workflow && !dirty ? workflow : await save();
    if (!saved) return;
    setView(initialRunView());
    await act(() => startRun(projectId, saved.id), t.studio.workspace.runError);
  }, [workflow, dirty, save, act, projectId, t.studio.workspace.runError]);

  const stop = useCallback(async () => {
    if (runId) await act(() => cancelRun(projectId, runId), t.studio.workspace.runError);
  }, [runId, act, projectId, t.studio.workspace.runError]);

  const answer = useCallback(
    async (nodeId: string, approved: boolean) => {
      if (runId) {
        await act(() => resumeRun(projectId, runId, nodeId, { approved }), t.studio.run.resumeError, () => setView(answered));
      }
    },
    [runId, act, projectId, t.studio.run.resumeError],
  );

  return { runId, view, live, busy, error, start, stop, answer };
}
