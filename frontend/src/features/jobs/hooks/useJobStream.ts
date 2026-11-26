import { useEffect, useState } from 'react';
import {
  jobDoneEventSchema,
  jobErrorEventSchema,
  jobLogEventSchema,
  jobStatusEventSchema,
  openJobStream,
  parseJobEventPayload,
  type JobLogEvent,
  type JobStatus,
} from '@/features/jobs/api';
import { mapErrorCodeMessage, useT } from '@/lib/i18n';

export interface JobStreamError {
  code: string | null;
  message: string;
}

export interface UseJobStreamResult {
  status: JobStatus | null;
  progress: number;
  message: string | null;
  bytesPerSecond: number | null;
  etaSeconds: number | null;
  logs: JobLogEvent[];
  error: JobStreamError | null;
  serverErrorMessage: string | null;
  isLoading: boolean;
  isComplete: boolean;
  isError: boolean;
  isEmpty: boolean;
}

type RawStreamError =
  | { kind: 'connection' }
  | { kind: 'invalid_event' }
  | { kind: 'server_code'; code: string | null; serverMessage: string | null }
  | null;

interface InternalStreamState {
  activeJobId: string | null;
  status: JobStatus | null;
  progress: number;
  message: string | null;
  bytesPerSecond: number | null;
  etaSeconds: number | null;
  logs: JobLogEvent[];
  rawError: RawStreamError;
  isLoading: boolean;
  isComplete: boolean;
}

function createInitialState(jobId: string | null): InternalStreamState {
  return {
    activeJobId: jobId,
    status: null,
    progress: 0,
    message: null,
    bytesPerSecond: null,
    etaSeconds: null,
    logs: [],
    rawError: null,
    isLoading: jobId !== null,
    isComplete: false,
  };
}

function appendOrderedLog(existing: JobLogEvent[], next: JobLogEvent): JobLogEvent[] {
  if (existing.some((entry) => entry.seq === next.seq)) {
    return existing;
  }
  const updated = [...existing, next];
  updated.sort((a, b) => a.seq - b.seq);
  return updated;
}

function extractEventData(event: Event): string | null {
  if ('data' in event) {
    const candidate: unknown = Reflect.get(event, 'data');
    return typeof candidate === 'string' ? candidate : null;
  }
  return null;
}

export function useJobStream(jobId: string | null | undefined): UseJobStreamResult {
  const t = useT();
  const normalizedJobId = jobId && jobId.trim().length > 0 ? jobId.trim() : null;
  const [state, setState] = useState<InternalStreamState>(() =>
    createInitialState(normalizedJobId),
  );

  useEffect(() => {
    if (!normalizedJobId) {
      setState(createInitialState(null));
      return;
    }

    setState(createInitialState(normalizedJobId));

    let closedByTerminalEvent = false;
    const source = openJobStream(normalizedJobId);

    const closeStream = () => {
      closedByTerminalEvent = true;
      source.close();
    };

    const handleStatus = (event: Event) => {
      const rawData = extractEventData(event);
      if (closedByTerminalEvent || rawData === null) {
        return;
      }

      const payload = parseJobEventPayload(rawData, jobStatusEventSchema);
      if (!payload) {
        closeStream();
        setState((prev) => ({
          activeJobId: normalizedJobId,
          status: 'failed',
          progress: 0,
          message: null,
          bytesPerSecond: null,
          etaSeconds: null,
          logs: prev.activeJobId === normalizedJobId ? prev.logs : [],
          rawError: { kind: 'invalid_event' },
          isLoading: false,
          isComplete: false,
        }));
        return;
      }

      setState((prev) => ({
        activeJobId: normalizedJobId,
        status: payload.status,
        progress: payload.progress,
        message: payload.message,
        bytesPerSecond: payload.bytesPerSecond ?? null,
        etaSeconds: payload.etaSeconds ?? null,
        logs: prev.activeJobId === normalizedJobId ? prev.logs : [],
        rawError: null,
        isLoading: false,
        isComplete: false,
      }));
    };

    const handleLog = (event: Event) => {
      const rawData = extractEventData(event);
      if (closedByTerminalEvent || rawData === null) {
        return;
      }

      const payload = parseJobEventPayload(rawData, jobLogEventSchema);
      if (!payload) {
        return;
      }

      setState((prev) => ({
        ...prev,
        activeJobId: normalizedJobId,
        logs: appendOrderedLog(prev.activeJobId === normalizedJobId ? prev.logs : [], payload),
      }));
    };

    const handleDone = (event: Event) => {
      const rawData = extractEventData(event);
      if (closedByTerminalEvent || rawData === null) {
        return;
      }

      const payload = parseJobEventPayload(rawData, jobDoneEventSchema);
      closeStream();

      if (!payload) {
        setState((prev) => ({
          activeJobId: normalizedJobId,
          status: 'failed',
          progress: 0,
          message: null,
          bytesPerSecond: null,
          etaSeconds: null,
          logs: prev.activeJobId === normalizedJobId ? prev.logs : [],
          rawError: { kind: 'invalid_event' },
          isLoading: false,
          isComplete: false,
        }));
        return;
      }

      setState((prev) => ({
        activeJobId: normalizedJobId,
        status: payload.status,
        progress: payload.progress,
        message: payload.message,
        bytesPerSecond: null,
        etaSeconds: null,
        logs: prev.activeJobId === normalizedJobId ? prev.logs : [],
        rawError: null,
        isLoading: false,
        isComplete: true,
      }));
    };

    const handleError = (event: Event) => {
      if (closedByTerminalEvent) {
        return;
      }

      const rawData = extractEventData(event);
      if (rawData !== null && rawData.length > 0) {
        const payload = parseJobEventPayload(rawData, jobErrorEventSchema);
        closeStream();

        setState((prev) => ({
          activeJobId: normalizedJobId,
          status: payload?.code === 'job_cancelled' ? 'cancelled' : 'failed',
          progress: prev.activeJobId === normalizedJobId ? prev.progress : 0,
          message: null,
          bytesPerSecond: null,
          etaSeconds: null,
          logs: prev.activeJobId === normalizedJobId ? prev.logs : [],
          rawError: {
            kind: 'server_code',
            code: payload ? payload.code : null,
            serverMessage: payload ? payload.message : null,
          },
          isLoading: false,
          isComplete: false,
        }));
        return;
      }

      closeStream();
      setState((prev) => ({
        activeJobId: normalizedJobId,
        status: 'failed',
        progress: prev.activeJobId === normalizedJobId ? prev.progress : 0,
        message: null,
        bytesPerSecond: null,
        etaSeconds: null,
        logs: prev.activeJobId === normalizedJobId ? prev.logs : [],
        rawError: { kind: 'connection' },
        isLoading: false,
        isComplete: false,
      }));
    };

    source.addEventListener('status', handleStatus);
    source.addEventListener('log', handleLog);
    source.addEventListener('done', handleDone);
    source.addEventListener('error', handleError);

    return () => {
      closedByTerminalEvent = true;
      source.removeEventListener('status', handleStatus);
      source.removeEventListener('log', handleLog);
      source.removeEventListener('done', handleDone);
      source.removeEventListener('error', handleError);
      source.close();
    };
  }, [normalizedJobId]);

  if (!normalizedJobId) {
    return {
      status: null,
      progress: 0,
      message: null,
      bytesPerSecond: null,
      etaSeconds: null,
      logs: [],
      error: null,
      serverErrorMessage: null,
      isLoading: false,
      isComplete: false,
      isError: false,
      isEmpty: true,
    };
  }

  const isStale = state.activeJobId !== normalizedJobId;
  if (isStale) {
    return {
      status: null,
      progress: 0,
      message: null,
      bytesPerSecond: null,
      etaSeconds: null,
      logs: [],
      error: null,
      serverErrorMessage: null,
      isLoading: true,
      isComplete: false,
      isError: false,
      isEmpty: false,
    };
  }

  let error: JobStreamError | null = null;
  let serverErrorMessage: string | null = null;
  if (state.rawError) {
    if (state.rawError.kind === 'connection') {
      error = { code: null, message: t.jobs.connectionError };
    } else if (state.rawError.kind === 'invalid_event') {
      error = { code: null, message: t.jobs.invalidEventError };
    } else {
      error = {
        code: state.rawError.code,
        message: mapErrorCodeMessage(state.rawError.code, t, t.jobs.genericError),
      };
      serverErrorMessage = state.rawError.serverMessage;
    }
  }

  return {
    status: state.status,
    progress: state.progress,
    message: state.message,
    bytesPerSecond: state.bytesPerSecond,
    etaSeconds: state.etaSeconds,
    logs: state.logs,
    error,
    serverErrorMessage,
    isLoading: state.isLoading,
    isComplete: state.isComplete,
    isError: error !== null,
    isEmpty: false,
  };
}
