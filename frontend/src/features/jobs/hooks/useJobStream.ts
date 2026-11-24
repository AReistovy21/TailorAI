import { useEffect, useState } from 'react';
import {
  jobDoneEventSchema,
  jobErrorEventSchema,
  jobStatusEventSchema,
  openJobStream,
  parseJobEventPayload,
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
  error: JobStreamError | null;
  isLoading: boolean;
  isComplete: boolean;
  isError: boolean;
  isEmpty: boolean;
}

type RawStreamError =
  | { kind: 'connection' }
  | { kind: 'invalid_event' }
  | { kind: 'server_code'; code: string | null }
  | null;

interface InternalStreamState {
  activeJobId: string | null;
  status: JobStatus | null;
  progress: number;
  message: string | null;
  bytesPerSecond: number | null;
  etaSeconds: number | null;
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
    rawError: null,
    isLoading: jobId !== null,
    isComplete: false,
  };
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
        setState({
          activeJobId: normalizedJobId,
          status: 'failed',
          progress: 0,
          message: null,
          bytesPerSecond: null,
          etaSeconds: null,
          rawError: { kind: 'invalid_event' },
          isLoading: false,
          isComplete: false,
        });
        return;
      }

      setState({
        activeJobId: normalizedJobId,
        status: payload.status,
        progress: payload.progress,
        message: payload.message,
        bytesPerSecond: payload.bytesPerSecond ?? null,
        etaSeconds: payload.etaSeconds ?? null,
        rawError: null,
        isLoading: false,
        isComplete: false,
      });
    };

    const handleDone = (event: Event) => {
      const rawData = extractEventData(event);
      if (closedByTerminalEvent || rawData === null) {
        return;
      }

      const payload = parseJobEventPayload(rawData, jobDoneEventSchema);
      closeStream();

      if (!payload) {
        setState({
          activeJobId: normalizedJobId,
          status: 'failed',
          progress: 0,
          message: null,
          bytesPerSecond: null,
          etaSeconds: null,
          rawError: { kind: 'invalid_event' },
          isLoading: false,
          isComplete: false,
        });
        return;
      }

      setState({
        activeJobId: normalizedJobId,
        status: payload.status,
        progress: payload.progress,
        message: payload.message,
        bytesPerSecond: null,
        etaSeconds: null,
        rawError: null,
        isLoading: false,
        isComplete: true,
      });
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
          rawError: { kind: 'server_code', code: payload ? payload.code : null },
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
        rawError: { kind: 'connection' },
        isLoading: false,
        isComplete: false,
      }));
    };

    source.addEventListener('status', handleStatus);
    source.addEventListener('done', handleDone);
    source.addEventListener('error', handleError);

    return () => {
      closedByTerminalEvent = true;
      source.removeEventListener('status', handleStatus);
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
      error: null,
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
      error: null,
      isLoading: true,
      isComplete: false,
      isError: false,
      isEmpty: false,
    };
  }

  let error: JobStreamError | null = null;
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
    }
  }

  return {
    status: state.status,
    progress: state.progress,
    message: state.message,
    bytesPerSecond: state.bytesPerSecond,
    etaSeconds: state.etaSeconds,
    error,
    isLoading: state.isLoading,
    isComplete: state.isComplete,
    isError: error !== null,
    isEmpty: false,
  };
}
